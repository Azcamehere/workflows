/**
 * Per-repository durable FIFO. Actual executors are dispatched directly; no
 * gateway Actions job or runner wait is needed for current registry contracts.
 * Each write has a durable intent and an independent outcome-binding checkpoint.
 */
const DEBOUNCE_MS = 1000;
const RETRY_MS = 60000;
const REPLAY_MS = 86400000;
const FAILED_MS = 7 * REPLAY_MS;
const ID = /^[1-9][0-9]{0,19}$/;

export class GatewayQueue {
  constructor(storage, { plan, validate = async () => true, dispatch, bind, pollRun, now = Date.now }) {
    this.storage = storage;
    this.plan = plan;
    this.validate = validate;
    this.dispatch = dispatch;
    this.bind = bind;
    this.pollRun = pollRun;
    this.now = now;
    this.tail = Promise.resolve();
    this.ingressTail = Promise.resolve();
  }

  // Storage I/O gates alone do not serialize external GitHub calls across requests.
  serial(fn) {
    const result = this.tail.then(fn);
    this.tail = result.catch(() => {});
    return result;
  }

  ingress(fn) {
    const result = this.ingressTail.then(fn);
    this.ingressTail = result.catch(() => {});
    return result;
  }

  enqueue(encoded, digest) {
    // Accept webhooks while the alarm is waiting for GitHub. Only short storage
    // mutations share the ingress lock, not cancellation or dispatch API traffic.
    return this.ingress(async () => {
      if (typeof encoded !== "string" || !encoded || encoded.length > 60000 || !/^[a-f0-9]{64}$/.test(digest)) {
        throw Error("Invalid queued webhook envelope");
      }
      const now = this.now();
      const seen = "seen:" + digest;
      if ((await this.storage.get(seen) || 0) > now) return false;
      const sequence = (await this.storage.get("sequence") || 0) + 1;
      const key = "event:" + String(sequence).padStart(16, "0");
      const expires = now + REPLAY_MS;
      // Set alarm before accepting. A crash cannot leave newly accepted work asleep.
      const alarm = await this.storage.getAlarm();
      if (alarm === null || alarm > now + DEBOUNCE_MS) await this.storage.setAlarm(now + DEBOUNCE_MS);
      await this.storage.put({ sequence, [key]: encoded, [seen]: expires,
        ["expiry:" + String(expires).padStart(16, "0") + ":" + seen]: { key: seen, expires } });
      return true;
    });
  }

  async archive(key, value) {
    const expires = this.now() + FAILED_MS;
    const failed = "failed:" + key;
    await this.storage.put({
      [failed]: { ...value, expires },
      ["expiry:" + String(expires).padStart(16, "0") + ":" + failed]: { key: failed, expires },
    });
  }

  async cleanup() {
    const expiries = await this.storage.list({ prefix: "expiry:", limit: 100 });
    for (const [index, { key, expires }] of expiries) {
      if (expires > this.now()) return expires;
      const record = await this.storage.get(key);
      if (record === expires || record?.expires === expires) await this.storage.delete(key);
      await this.storage.delete(index);
    }
    return expiries.size >= 100 ? this.now() + RETRY_MS : null;
  }

  alarm() {
    return this.serial(async () => {
      // Rearm before every network action, including recovery after a Worker restart.
      await this.storage.setAlarm(this.now() + RETRY_MS);
      const nextExpiry = await this.ingress(() => this.cleanup());
      // Retry outcome binding separately; it must never cause a second executor dispatch.
      const pendingBindings = await this.storage.list({ prefix: "binding:", limit: 1 });
      for (const [key, item] of pendingBindings) {
        if (item.due > this.now()) continue;
        try {
          await this.bind(item.runId, item.binding);
          await this.storage.delete(key);
        } catch (error) {
          // A permanent first-binding error cannot starve later bindings.
          const due = this.now() + Math.max(RETRY_MS, error.retryAfterMs || 0);
          await this.storage.put("binding:" + String(due).padStart(16,"0") + ":" + item.runId, { ...item, due });
          await this.storage.delete(key);
          console.error("Direct dispatch outcome binding pending", item.runId, String(error?.message || "").match(/\(\d{3}\)/)?.[0] || "unavailable");
        }
      }

      let active = await this.storage.get("active");
      if (!active) {
        const pending = await this.storage.list({ prefix: "event:", limit: 1 });
        if (!pending.size) {
          if (pendingBindings.size) return;
          // Do not delete an alarm concurrently installed by newly accepted ingress.
          await this.ingress(async () => {
            if ((await this.storage.list({ prefix: "event:", limit: 1 })).size) {
              await this.storage.setAlarm(this.now() + DEBOUNCE_MS);
            } else if (nextExpiry === null) await this.storage.deleteAlarm();
            else await this.storage.setAlarm(nextExpiry);
          });
          return;
        }
        const [key, encoded] = pending.entries().next().value;
        let actions;
        try {
          actions = await this.plan(encoded);
          if (!Array.isArray(actions) || actions.length > 100) throw Error("Invalid direct dispatch plan");
        } catch (error) {
          const retryKey = "plan-retry:" + key;
          const attempts = (await this.storage.get(retryKey) || 0) + 1;
          if (attempts < 5) {
            await this.storage.put(retryKey, attempts);
            return;
          }
          await this.archive(key, { encoded, reason: "planning-failed" });
          console.error("Direct dispatch planning failed; retained for recovery", key);
          await this.storage.delete(key);
          await this.storage.delete(retryKey);
          await this.storage.setAlarm(this.now() + DEBOUNCE_MS);
          return;
        }
        await this.storage.delete("plan-retry:" + key);
        active = { key, count: actions.length, next: 0 };
        const records = { active };
        actions.forEach((action, index) => { records["action:" + key + ":" + index] = action; });
        await this.storage.put(records);
      }

      if (active.retryAt > this.now()) {
        await this.storage.setAlarm(active.retryAt);
        return;
      }

      // One bounded executor POST per alarm; repositories run independently.
      // No polling of Actions runners and no spawned gateway job for direct work.
      if (active.next < active.count) {
        const key = "action:" + active.key + ":" + active.next;
        const action = await this.storage.get(key);
        if (!action) throw Error("Missing durable dispatch intent");
        if (active.waitRunId) {
          let run;
          try { run = await this.pollRun(active.waitRunId); }
          catch (error) {
            if (!/\(404\)/.test(String(error?.message || ""))) throw error;
            run = { status: "completed", conclusion: "missing" };
          }
          if (run?.status !== "completed") return;
          if (run.conclusion !== "success") await this.archive(key, { action, reason: "fallback-" + run.conclusion });
        } else if (active.started) {
          // A previous invocation died after writing intent. It may have dispatched;
          // retrying a non-idempotent GitHub POST could publish twice.
          await this.archive(key, { action, reason: "unknown-dispatch-result" });
          console.error("Direct dispatch result ambiguous; retained for recovery", key);
        } else {
          let valid;
          try { valid = await this.validate(action); }
          catch (error) {
            if (error.rateLimited || (active.validationRetries || 0) < 4) {
              const retryAt = this.now() + Math.max(RETRY_MS, error.retryAfterMs || 0);
              await this.storage.put("active", { ...active, validationRetries: (active.validationRetries || 0) + 1, retryAt });
              await this.storage.setAlarm(retryAt);
              return;
            }
            valid = false;
          }
          if (!valid) {
          // A partial fanout cannot be replayed through the gateway without risking
          // duplicate writes. Preserve only the stale intent and continue.
          await this.archive(key, { action, reason: "stale-dispatch-contract" });
          console.error("Direct dispatch contract changed; retained for recovery", key);
          } else {
          await this.storage.put("active", { ...active, started: true });
          let response;
          try {
            response = await this.dispatch(action);
          } catch (error) {
            const status = /\(([1-5]\d\d)\)/.exec(String(error?.message || ""))?.[1];
            // Confirmed throttle/not-yet-visible executor responses did not dispatch.
            if (error.rateLimited || status === "429" || (status === "404" && (active.retries || 0) < 4)) {
              const retryAt = this.now() + Math.max(RETRY_MS, error.retryAfterMs || 0);
              await this.storage.put("active", { ...active, started: false, retries: (active.retries || 0) + 1, retryAt });
              await this.storage.setAlarm(retryAt);
              return;
            }
            await this.archive(key, { action, reason: status ? "github-" + status : "unknown-dispatch-result" });
            console.error("Direct dispatch failed; retained for recovery", key, status || "unknown");
          }
          if (response !== undefined && action.fallback) {
            const runId = String(response?.workflow_run_id || "");
            if (ID.test(runId)) {
              await this.storage.put("active", { ...active, started: true, waitRunId: runId });
              return; // keep later direct events behind earlier fallback routing.
            }
            await this.archive(key, { action, reason: "fallback-missing-run-id" });
          }
          if (response !== undefined && action.binding) {
            const runId = String(response?.workflow_run_id || "");
            if (ID.test(runId)) {
              const due = this.now();
              await this.storage.put("binding:" + String(due).padStart(16,"0") + ":" + runId, { runId, binding: action.binding, due });
            } else {
              await this.archive(key, { action, reason: "missing-run-id" });
              console.error("Direct dispatch response missing run ID", key);
            }
          }
        }
          }
        // Advance before removing the intent. A restart never replays a completed POST.
        active = { ...active, next: active.next + 1, started: false, retries: 0, waitRunId: null, validationRetries: 0, retryAt: 0 };
        await this.storage.put("active", active);
        await this.storage.delete(key);
      }

      if (active.next === active.count) {
        await this.storage.delete(active.key);
        await this.storage.delete("active");
      }
      await this.storage.setAlarm(this.now() + DEBOUNCE_MS);
    });
  }
}
