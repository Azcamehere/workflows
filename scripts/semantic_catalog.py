from __future__ import annotations

from typing import Final

# These are semantic decisions, not implementation identities. Hashes are only
# safety guards: a source must still be one of the reviewed implementations
# before the synchronizer binds it to the shared purpose-level workflow.
SEMANTIC_WORKFLOWS: Final[dict[str, dict[str, object]]] = {
    ".github/workflows/azp-model-release.yml": {
        "name": "AZP Model Release",
        "canonical_hash": "d97ccb161c6ef03fda005a7053d4de85c1cd9cf97785ccf7a8e777ca5ef31ee5",
        "generalized": True,
        "source_hashes": {
            "d97ccb161c6ef03fda005a7053d4de85c1cd9cf97785ccf7a8e777ca5ef31ee5",
            "c43f374050664d850b17bfd5ceb78a1911b3cdf1e306448609944c02949e32aa",
            "d8c762275c29a2b6fd557eca12c44756ec7235d4c7fb03a9a447eecc5838eaa0",
            "568a9897992715e3f68494df838280782f3802894d1443e8116515f59e7d9335",
            "2035037f33e3e03869b40dee3f370dc5ddc7624d7739a14387e75279d789464a",
            "68ae6a768bec59f03798cbe48aabe8f40fa6a766ac1b7f4de4d3fe263e6b239c",
            "a9972b81ec5bacc17dd1c0e940d33db72f01ffed2731912009de3c1162ef8225",
            "6a8a4056fd16575bc5467fe85cd817c210246759bb14c77410a6d24843cd056f",
            "dcb6b7518a06d3dc61e567155044371fd6bd8b31027e0b70fed1aff8c18afd4e",
            "3410ad7b1417abab4d9a83d2722e498b82804b1ac21e87bb2329ec645b0760b2",
            "ef7cbad07655eecfac60a227b0b2aaafc5176d188cd3f196e298aaa644d4022f",
            "6c427bb8947e75e2b24dffba12970f6b06109612995bfc29765745efe5e678b6",
            "df219e18f056f70c71d3f68c3a73a8ce5d8b3834525f018f7e663f1f7073ab8f",
            "14fb07a3c131ebc9bc352b5fe31e82b9d451fac8625b7c355261e7f066e481a2",
            "c53b3701ed073a143ff089ff92b0b3ecf4e6316ea04631734b18898fb0613255",
        },
    },
    ".github/workflows/azp-sign-release.yml": {
        "name": "AZP Sign Release",
        "canonical_hash": "9d040ed4df24c15ab7880f31230c7c6894f87fedea25cac360273d0ec8e4e6de",
        "source_hashes": {
            # Reviewed as equivalent, before and after the signing-step hardening
            # (missing key fails, pinned @azphalt/azp without install scripts, upload not masked).
            "39ea6636c4df27ad72afc857325be6c5850c014589e7542ab529bda5e644b565",
            "025b006118f31a5a39a1c6bae19866537e9f34e2c4c143c9b840d2bff2728bb2",
            "47f02bed52d4d800359bf6b462c8d0fa7706a786a11265e55d67407b54063496",
            "9d040ed4df24c15ab7880f31230c7c6894f87fedea25cac360273d0ec8e4e6de",
        },
    },
    ".github/workflows/issue-summary.yml": {
        "name": "Issue Summary",
        "canonical_hash": "9158d4587eeca12602514ad7da12f02c600029539ba1567bf63b405d972b65ff",
        "source_hashes": {
            "9158d4587eeca12602514ad7da12f02c600029539ba1567bf63b405d972b65ff",
            "796ddbe048f79d73cbc353f7f6c7a2f9730c92e285c4c69c66e7177834d617f3",
            "c6534bad6ca4dbda9ce365f12a5894a92729d6be5e2e0bb4944b192812aa11e2",
            "d457c0809e0b9d1cd9a70044eaab8f8e0aa11197ba25a0a9c97aab620f155afa",
        },
    },
    ".github/workflows/android-play-release.yml": {
        "name": "Android Play Release",
        # HereLiesAz/QuicLoc: central Play trigger with its own version file
        # and verified upload-keystore project action.
        "canonical_hash": "c7e435bc33db1508560b4f5e700570d3f9544ce3d2efa16b4b7df2a60ee3c1f4",
        "generalized": True,
        "source_hashes": {
            # HereLiesAz/stencil-artist: closed alpha testing.
            "d290efe171c9d2fe5a8ed1fe2ee00c4a1447fad0f60cfe7ff26f6a9788a989c5",
            "ac44188d4c7565cc56dbd79c4923ba865a3fbe72084b9c6f661beb3a008e5325",  # QuicLoc Play Release trigger contract
            # HereLiesAz/MeatPiety:.github/workflows/android-play-release.yml
            "d6b05a5e8890cf72879a0e5347ae9f3b5b1f125e8df667ae48b0d1c9b2157a9f",
            # HereLiesAz/MadeMeDance:.github/workflows/android-play-release.yml
            "2a900a0c5f9e6a75390b11a60093529d4f775c379a04a96f307c909e57e1f95b",
            # HereLiesAz/QaRd:.github/workflows/android-play-release.yml (play flavor AAB)
            "617566c4513d3e88abea339ba9723714bccf7390b9e5d7a1354933621e7555bd",
            # HereLiesAz/TheLexorcist:.github/workflows/android-play-release.yml
            "53349028cffc368ccfbe136de8b8172f2e630bef5f3af7b03bb82d928e79060c",
            # HereLiesAz/IDEaz:.github/workflows/android-play-release.yml (play build type AAB)
            "c7e122f70a64cbbe2e7ea3f19b61c68313686693ada5e2b804f766f2fc7bb361",
            # HereLiesAz/BarCodeNcrypt:.github/workflows/android-play-release.yml (default branch master)
            "e9c5ba36a9b494bf92d79514d40dc97110d9331eeb2b7ec7060df8782501ce47",
            # HereLiesAz/illumera:.github/workflows/android-play-release.yml
            "2d029665f7809ab5218d583d5ad5b98ce5d85b9cc064831ed07a58bd3894af49",
            # HereLiesAz/CleanUnderwear:.github/workflows/android-play-release.yml
            "e02a72a6cc15e9eee828c04ba812cca236b4326e471c55c67816e18d0940ecba",
            # HereLiesAz/SmartFolders:.github/workflows/android-play-release.yml (manual dispatch only)
            "1d1e6671ad020a4d4c0b7ef2c73d161414f626fa17539177d4c02e18baf51c30",
            # HereLiesAz/Graffux:.github/workflows/android-play-release.yml
            "fd7179563bcfcc2c558c9985f18bd15e15d1952fa910b846fe7713eae782408f",
            # HereLiesAz/LogKitty:.github/workflows/android-play-release.yml (R8 bundle incl. dynamic :feature:stats)
            "f5d79117171d76ee365f4ac21a2b78228b239139d8d9cf59ec0a9bd9ee0db37d",
            # HereLiesAz/sir-match-a-lot:.github/workflows/android-play-release.yml
            "068a7a9a72ccdf8fbac63c554b26c020ec65dbe641172660cdcf4c59ec2716e5",
            # HereLiesAz/Click:.github/workflows/android-play-release.yml
            "02db3644ad2cb6dda28a37c0226802872ce9670073e3be40ac705092a23db6f6",
            # HereLiesAz/WaveFrom:.github/workflows/android-play-release.yml
            "e8e02324dee6816c38b4d1c042ca463f6918ade0bf3ebed3c94f385e1dca1d1b",
            # HereLiesAz/lamplight:.github/workflows/android-play-release.yml
            "7a7be2c62c438ffd9da17d53b0a434a6954f71f28892375059704ce70f660d78",
            # HereLiesAz/ReUp:.github/workflows/android-play-release.yml
            "56aed18f0f8622ba8e2a36d4c9dfb07fb172e5eb87771aa2210cfc38f1ebe18a",
            # HereLiesAz/clappiest:.github/workflows/android-play-release.yml
            "7e1f7b2df929fc1820ccd163a0f848e35fda67d4aac85a3c4ff7f62573423551",
            "c7e435bc33db1508560b4f5e700570d3f9544ce3d2efa16b4b7df2a60ee3c1f4",
            "9f62916fd29cb8ceed1a342fe12a5e7d3edeea9b81603064406163ed81453127",
            "09adb91f6846d345ebb261ae428ad9412bfbfac6fe1d1192a726b84546b46928",
            "e27bd12865d67d2b1c70163a463a38a043c90869fd8d319a4097d7b2412852ed",
            "bc33a453efa94395260c9b521a0fc01da92a27a8da0181d2c598770148ee6007",
            "f637fcde293eeaaa50671b2f6313751cd044a6419c37ebba3678dd702940d94a",
            "48cc88893221e4dbfa9bdede0cec35d7fcd6932f3d4d472cf496284e59d19c18",
            "441264e5b5c2542d4213fa4b25dc3c4eaf061a4ea8b2cd64ebe4dba0aed61d84",
            # HereLiesAz/LogKitty:.github/workflows/play-publish.yml without its bare `on: push`
            # (dispatch-only; the push trigger rebuilt a signed bundle on every push to every branch).
            "df112d8b1aca0ce4becf377934ec040932583ee15d96862684ef6fab81e06d81",
            "d469abed7144cbed30feaf51455bdc0bc039b6bb9978968ff5a534d361e31828",
            "825e6e5a5cbc7d80f2854e239557599c354131b24dee94d3c14b806f640ce98b",
            # HereLiesAz/morphont:.github/workflows/android-play-release.yml (push to main + dispatch)
            "00b778f4976e1d25ba89bec60971e5ff4031a5df976534ef0d2dfd8aa36b33ed",
            # HereLiesAz/aive:.github/workflows/android-play-release.yml (push to main + dispatch)
            "241b4583d7885007973042f4012d5599162d3846fda0fe5daf018446ab496e76",
            "a95687c1a4f8af0ad53e5d420d557fc7237dd2f97d70d63201ac4cdff6edb6c6",
            "b97bd64bdcefbb35d0e33cd76c966052f13342e26a4e5fcdf1650a95cb994b0e",
            # HereLiesAz/hereliesaz.github.io:.github/workflows/android-release-aab.yml
            # is intentionally NOT generalized. That repository has a legitimate
            # bespoke release/deployment pipeline and keeps its dedicated executor.
            # HereLiesAz/QaRd:.github/workflows/play-release.yml — see PURPOSE_PROFILES
            # for the pem-chain signing / bundlePlayRelease / tracks-from-inputs profile.
            "dee6f7b8f329c64093b03787ecab565a92a6eab18a8a14c5d5d49d6815e045d0",
            # HereLiesAz/CueDetat:.github/workflows/play_publish.yml — see
            # PURPOSE_PROFILES for its pem-chain / git-commit-count-versioned profile.
            "c99c3eed02d6deb557eaba891c904d3fcdabde1c27a518dee8c7e8e422b92b98",
        },
    },
    ".github/workflows/android-github-release.yml": {
        "name": "Android GitHub Release",
        # HereLiesAz/QuicLoc: bundletool-fused universal APK from signed AAB.
        "canonical_hash": "41ccb8c30d393fdc42a44d3b208b179f948ebc44e1c316c4e78b76f627f3bb3c",
        "generalized": True,
        "source_hashes": {
            "406ccaf4c0bda72c474888723e92296231db69a7f0b58052336064fa6295d417",  # QuicLoc GitHub Release trigger contract
            # HereLiesAz/rifling: reviewed manual Android release trigger.
            "f87217b6361c35b08c3530b79a0ba8ed2114ade622e2aaf173fc1c0db79989ca",
            # HereLiesAz/rifling: every main push, plus manual dispatch.
            "28da03bee80979b975e8dd8f5d9d278de59957a9b31e665638038b1bd48f426d",
            # HereLiesAz/MeatPiety:.github/workflows/android-github-release.yml
            "3cd23c10466cf2e39495201851059130cebe05892298fbaa7fc1f996fc910c39",
            # HereLiesAz/Guillotine:.github/workflows/android-github-release.yml
            "0133e412c2a64c4edc936746849a00081d7bb7992d2fc2f257ac18f0fca67622",
            # HereLiesAz/MadeMeDance:.github/workflows/android-github-release.yml
            "3b7526934ce3ce3fb78aaee9c51fbf1f352bbe5ca2d1b55de2c7f117d79c2bca",
            # HereLiesAz/CueDetat:.github/workflows/android-github-release.yml
            "cfe3be78c9ec54d03bd41fc0798ba444749746cb398380dd4e160d40e7c3d88b",
            # HereLiesAz/QaRd:.github/workflows/android-github-release.yml (foss flavor APK)
            "1b216cda59456992848c94116ff84b1760cd611f23b95abec42abd128021936d",
            # HereLiesAz/TheLexorcist:.github/workflows/android-github-release.yml
            "9499cb9e58121ffdd6224419428fbbe547aea333580b565b3992d3459af0f53d",
            # HereLiesAz/IDEaz:.github/workflows/android-github-release.yml (universal APK via bundletool)
            "9ee4ac3912b49da83bba40abd121f12eae09825b5ce25a32acbbc42e72506920",
            # HereLiesAz/BarCodeNcrypt:.github/workflows/android-github-release.yml (default branch master)
            "7e2589947ac5662d2fa61136bb131c8a413bbfdea5229f9850060ec0886d3098",
            # HereLiesAz/illumera:.github/workflows/android-github-release.yml
            "4104c9193e797a14d126b161d4bca1da9e373c8033eb7293f5a5d0583744374f",
            # HereLiesAz/CleanUnderwear:.github/workflows/android-github-release.yml
            "8480e31ce0d826d69298f8fe2d1ba17d4c5860bd8384a80c1bd0ec625ba61e7c",
            # HereLiesAz/SmartFolders:.github/workflows/android-github-release.yml
            "e31ad06861f0a692bad1aaf298e903a49b296bdce51b64a1274e545304edaffd",
            # HereLiesAz/camera-unroll:.github/workflows/android-github-release.yml
            "b34709045b554c7da6641350bf3161e94e4a0aa66f1bedb27ee084c24947a104",
            # HereLiesAz/stencil-artist:.github/workflows/android-github-release.yml
            "e4f9b2089ad57815c39095c220f29dcdc9fc835477bc070c55a44503b29aaa2a",
            # HereLiesAz/Graffux:.github/workflows/android-github-release.yml
            "cfe7dd1864cf73f23cbd4f295fc87e0ee8e66e479c0339289834d3743bd3905b",
            # HereLiesAz/LogKitty:.github/workflows/android-github-release.yml (universal APK from bundle)
            "ff26ec1fb2f58be57c00f7a9fe121d49ae2d572148764f71055dec1b239e39d9",
            # HereLiesAz/sir-match-a-lot:.github/workflows/android-github-release.yml
            "8c83b076ae5f68fc1e4309f1b942a30afad2be6f8f5ba6359e2b67b372027322",
            # HereLiesAz/Click:.github/workflows/android-github-release.yml
            "465d3ade7631f4fa8395951316b1eb88d4a5c0a54313be1068417c3d90b1085c",
            # HereLiesAz/WaveFrom:.github/workflows/android-github-release.yml
            "aacfe59fcc6db506f1ec38a106c1a6b93789902edc33668b4c935040939a2694",
            # HereLiesAz/lamplight:.github/workflows/android-github-release.yml
            "e8662ef790000809bc906ffab8f356009ea661d8cc6db99a64b94d7f0af2a533",
            # HereLiesAz/ReUp:.github/workflows/android-github-release.yml
            "57b8630e4ef406195f2679abd1ce8165213ddddb1f068ccd47692c090b20d6d6",
            # HereLiesAz/clappiest:.github/workflows/android-github-release.yml
            "81f3a76fdf8177d03e7c7eedea2f86815ef85971bb30afb1fc24a3e6c722d111",
            # HereLiesAz/infinite-prompts:.github/workflows/android-github-release.yml (push to main + dispatch)
            "dd64a91405ca854bee21af8fd26a5a6dbef71c7e74257e368510ba31c13f24a3",
            # HereLiesAz/morphont:.github/workflows/android-github-release.yml (push to main + dispatch)
            "ecf7abccfbe523d0ebf901d4f64f7cfb462532f16a7b8b49daff5b53feaf5c31",
            "41ccb8c30d393fdc42a44d3b208b179f948ebc44e1c316c4e78b76f627f3bb3c",
            "4574d6f09eca2407de0f4303494e984c4bba5b3edcc035a5903824ce0ef58315",
            "09588a228454cd17abb67313111597bf62edf69ac9286a225bed91913b7ffb35",
            "aeb8bc10311d29a49ceb316a824021c2ef6f17847d459bea89ace81f5f96c1df",
            "ccc871738c362676351da341dfbf003900ea0578380395818594fb2ed6852579",
            "66b945d96e416473a7bf667158784b6b6175b8afbcc922bc073d17a22387fa24",
            "f74f4d32dcd258fd1e13fccce422b3900ce7eb50cfbd20e31a5dc9848f179348",
            "67ce04785215b3aacb24ff9d7703d6e87bfed3aacdf4ab3bd780540c47bb18cb",
            "0734d0c56fd8fc16abd5aee34a30f1170e6b42abafae354aff05eee485e54704",
            "e6dc8ef902c25e4c1b5dfcc338526e617afb9e104fb1cadbaac740ab7b259d3e",
            # HereLiesAz/Middleman:.github/workflows/android-github-release.yml
            "5a0dcbd891f28129e9994754ae5633768603aeabd45025b4670eb672416e4003",
        },
    },
    ".github/workflows/android-dependency-update.yml": {
        "name": "Android Dependency Update",
        "canonical_hash": "05e2b3435ae6c44dfac330372257beb8ccd0b4046cd7fb66bff57fabefb799e3",
        "generalized": True,
        "source_hashes": {
            "05e2b3435ae6c44dfac330372257beb8ccd0b4046cd7fb66bff57fabefb799e3",
            "ba191c6a57ff4008bd50e08df3f5b931095de753fddb7a669f3d66445c2032a0",
            "8e5f1bac9cf34a4b89d0d49d1a137c46a18212420d820f3103e5020b6628a0ff",
            "320489791ba36be59acabf9ac3b0267bfaab93e7e68e4b40700a5016a90bc1ef",
            "218d0b95a059b7c0e559590cf074b99f3fa1cbc6896cdab316133bc39d110704",
            "389bc8192c50e3f60e771d6f8f254f25ddc639bb41cd33e86109cda171b3ef25",
        },
    },
    ".github/workflows/codeql-scan.yml": {
        "name": "CodeQL Scan",
        "canonical_hash": "b1daefb6a9ccf116f965927078d197b7fd77c4e35093258e05c5a0c5c0660417",
        "generalized": True,
        "source_hashes": {
            "a524ceeb0890b7c6ec820412ee6568fde448310a8fdea8cf80179553e7d281f9",
            "b1daefb6a9ccf116f965927078d197b7fd77c4e35093258e05c5a0c5c0660417",
            "e16a42da22d3d1d1fcc2027f8904587003b09a058f1ace5135d131a4eac2b288",
            "7e105503a4469dc6efca0ac829f5bb9a6ab2ea6a9e18d674b842fc83340510b6",
            "1c85cedbe13e2334c6ec9d887ee06ee6fc81827311b8ed50278de225b90f17ba",
            "9e3b56da6fe8e52662f6e9fff25d1bfb9d4285673008a6b13cc4af7ccbed2e59",
            "888afc38304e373a2efcb201edf4be0eb263cb606ec4498f377e7972ba976fac",
            # HereLiesAz/azphalt:.github/workflows/codeql.yml — actions, JS/TS, and the Kotlin in
            # apps/storefront-cmp built by hand (purpose profile below).
            "6649c58e422ab9b7f0b9ffcd8063f5af06360d14d60d48a054e8668342379c1d",
        },
    },
    ".github/workflows/website-sftp-deploy.yml": {
        "name": "Website SFTP Deploy",
        "canonical_hash": "b0ef23a564e122b032f710d57a50a0d08fa49b142386df869c99f960f4e5be8b",
        "generalized": True,
        "source_hashes": {
            "b0ef23a564e122b032f710d57a50a0d08fa49b142386df869c99f960f4e5be8b",
            "961e61bc138f682e09cad9b4318e0b44ca82719e751bda9b3594acc1b7937c27",
            "31afe4d12a10ef30e8475e959100df371e0384d5af5dab8b41feb42fa1758291",
            "aab5ef3d85c2ac59d48c828207dbb273c22eacfc9d84e3f28faa96e44eb78a05",
            "8b42bbc29b2f1b8ab416a72cd6b2ed04c37811d4ec358ea24c5a4640773474fc",
        },
    },
    ".github/workflows/github-pages-deploy.yml": {
        "name": "GitHub Pages Deploy",
        "canonical_hash": "9bd5fb364cd651740b033f1ecb695a2d30320c49855e4d4adb8a0db0304c964a",
        "generalized": True,
        "source_hashes": {
            # HereLiesAz/photo-unroll:.github/workflows/github-pages-deploy.yml (wasm PWA)
            "9bd5fb364cd651740b033f1ecb695a2d30320c49855e4d4adb8a0db0304c964a",
            "d1844a01e1857f3511fc8aa6bf0f90a668d82829dbe34e58111beabfaa0bb106",
        },
    },
    ".github/workflows/ci-validation.yml": {
        "name": "CI Validation",
        "canonical_hash": "5fe909668facbf1604c5b7b3b84ba42ecff633f5ed2a52a4ba54180d8a0053d0",
        "generalized": True,
        "source_hashes": {
            "5fe909668facbf1604c5b7b3b84ba42ecff633f5ed2a52a4ba54180d8a0053d0",
            "52ca995d48319a2c683fa64cd248e8cdab22514d19dd7df731d47adc7db6e3cd",
            "1e1a288d8b11d79b01237145826c5d0dd03a1398dc40685fefbe5ab1e9ec66e7",
            "76ed7e227ffb3569d5c7ff6dc196e029a9be297c6e18413c0dce509f48d0a1ac",
            "10548e68e51337b353f1bb359e619b9e4e541e09028b3d67bec2ab33f3f65065",
            "b39fb843f7d476e46f871a0d9893e572be0c10158021ef707640b7d3f2baa721",
            "0b7b065e8862e6c031ece662ec8e4a6b3f38ce4e1eb665d2abb38dc0bd3453ff",
            "41fe12a37af090d9bbb2d801dc044c858f4620f9215678277c71d9a83a5fd22d",
            "e0453104ae87efbcbaff88ffbf48bb4f13960d6793b9b0961e26930e9738b5c3",
            "efd2a9e25587d0b98bfac920bbece460f9391789dddc7b2f49d20a318b2a1826",
            "802e95696b2de19f1ee773ff2bbd52f361bcddf92eb5320c2279abda51c0de46",
            "9f8a0b11a0bcc7c92f361efebd7d443dfdcb9e92516378b9d689eee0a10222bd",
            "ecd3d0b9d749eee197622cfcd6eec22c54bf46270553ec35253297ed9d4d8674",
            "ca84d43ee0762c0d02fb98325047a1b5aee2be2c832c16972af7775c265e465a",
            "9f8da3bca25bfd3dc0b79ccbf911454b10d940e597e3bfeed73995cdc8bd8551",
            "3b152efa3c299bbb83309c04d844b1292a3346a844ba1d3193a6beaa7a5c0699",
            "f8094e4c2c08c047dc17b2ccb7766dab14eeb775d66238b2c1f93c06fe995cce",
            "8d0bee7aa3ab78d04396737b8f3fdde27eb3f4164f501979a811cac647b569b7",
            "6ab641050248a526163bd43e627e6bf32c80a618fa1b0bfb4dbf3d24e1e8c697",
            # HereLiesAz/onwordly:.github/workflows/experiment.yml — one-off/repeatable
            # arithmetic curriculum experiment; shared CI runner with artifact capture.
            "a14103076f04d0dcf7520701410782ec0ef741cd41fcbb42c54b8b7c169be69a",
            # HereLiesAz/onwordly:.github/workflows/kaggle-experiment.yml —
            # Experiment 001 submitted to Kaggle GPU compute by the shared executor.
            "89de5ece52df893092d584de3375396b32bc294f5212bc274130a540424a93fc",
            # HereLiesAz/aive:.github/workflows/orchestration-specialist-training.yml —
            # Orchestration v2 specialist training on centralized Kaggle GPU compute.
            "8d6665414985e370ab0f1227d15102696a92757585ddbb4266b5a4fe1f5c105b",
            # HereLiesAz/azphalt:.github/workflows/ci.yml — the pnpm workspace, the conformance
            # fixtures and the Compose storefront (purpose profile below).
            "37131af38d354a990188382a11ac85f23a67e4e72d054eb32b614b7ca17a6a61",
            "60c8cb4ab8364f08369e2fae3b9a8322825d0a596405966da26a7889e98501a8",
            "b662b29aa007235e906bac5ae76e05b1f0573f4599f76125dfbeda4acfd89864",
        },
    },
    ".github/workflows/multi-platform-app-release.yml": {
        "name": "Multi-Platform App Release",
        "canonical_hash": "2150463fc5eba564d0d1a6069b40aef1f36333d8a30d0f2cd0ec8938000a802b",
        "generalized": True,
        "source_hashes": {
            # Infinite Prompts: exact reviewed desktop-release trigger; the central executor builds all four architectures.
            "68f16ede7baf6728a658467baaf49a6b21c696ed26c6e5b17eacd377252b7f2e",
            # HereLiesAz/Burning-iBridge:.github/workflows/desktop-release.yml — Kotlin/Compose Linux + macOS.
            "fd6bc817807cbaf9fab75f5967941c6e54b27d6418cd6743c456b1a1074e6953",
            # HereLiesAz/sir-match-a-lot:.github/workflows/desktop-release.yml — Compose Desktop installers.
            "954da55c4f56dca0fff3cd1e01e7ca2fc3105be9ae6891e72cf005d7af5987f0",
            # HereLiesAz/illumera:.github/workflows/desktop-release.yml — Tauri desktop
            # (Windows, macOS, Linux), webOS/Tizen TV packages and the Roku channel.
            "7d870343f471c1c3f1a3d2e0a6712af45c74b500a3b0b32f6069ac3493eb09c0",
            "2150463fc5eba564d0d1a6069b40aef1f36333d8a30d0f2cd0ec8938000a802b",
            "91d73e21d7385b0155e9193b8d718f1e9d3ecb5fce92401f0fc06d9bd41aadb8",
            "d8c9826d6991f1fd657934457f0a73d3e018ccbc802e0186c4b40a501d621337",
            # HereLiesAz/morphont:.github/workflows/desktop-release.yml — Compose Desktop installers
            # (Windows .msi, macOS .dmg arm64 + x86_64, Linux .deb/.rpm).
            "00754654f0cb1d3d98f9e7152bcc9575aacbb6d35bbb6e285e7287b0f5ea68dd",
            # HereLiesAz/Middleman:.github/workflows/desktop-release.yml — Compose Desktop installers from :composeApp
            # (Windows .msi, macOS .dmg arm64 + x86_64, Linux .deb/.rpm); purpose profile below.
            "3a5b92d9fba6c2af0272f1dd00a7a6ff6c96e8899accbd880a3c15d0d4e24ec6",
            # HereLiesAz/stencil-artist:.github/workflows/desktop-release.yml — Compose Desktop installers from :desktopApp
            # (Windows .msi, macOS .dmg arm64 + x86_64, Linux .deb); purpose profile below.
            "61865bceebcc36e8848a886b0b96ec068066d6627b31010288fc138c60cc1c9b",
        },
    },
    ".github/workflows/artifact-github-release.yml": {
        "name": "Artifact GitHub Release",
        "canonical_hash": "57c23f2489e4e00b40c10a98d12610d6f95b36b66ee7a242236be21f3058a114",
        "generalized": True,
        "source_hashes": {
            "57c23f2489e4e00b40c10a98d12610d6f95b36b66ee7a242236be21f3058a114",
            "3ee242e7f4214889ba314e70ef51aec8553ec25bfe5965b9bfb7a89ea08e4a9d",
        },
    },
    ".github/workflows/maven-package-publish.yml": {
        "name": "Maven Package Publish",
        "canonical_hash": "968458e29535134b77927dbc8ec6c653ad070e0b6e9cd30f7ac9063544eb14e9",
        "generalized": True,
        "source_hashes": {
            "968458e29535134b77927dbc8ec6c653ad070e0b6e9cd30f7ac9063544eb14e9",
            "03e2f1e420d12d9cc0a7cdbd64594ac76c6f5025b064f43083b57b0714cf087a",
            # HereLiesAz/convey:.github/workflows/publish-packages.yml (push to main + dispatch) —
            # Compose Multiplatform library to its own GitHub Packages under the commit's short SHA.
            "215e8d0a4edb6b84b3bb8540240e82560de074b24b06b424da07771c49b06bc7",
            # Reviewed multiplatform library publication sources; shared Maven executor.
            "7cb4966f3c65cc1ad094c9d7357912b4a804331f538fd349abc13d7017b4093b",
            "998889580873f8e8b9c8a87a9af03e19bcbbed0660d90ec3205e1b2830e3ba5c",
            # HereLiesAz/otherwise: docs/reviewed-sources/otherwise-publish-kotlin.yml (tag push + dispatch), GitHub Packages only.
            "2c2dd91424df209158b4f7d54dc3d861840d0fbdd03a3db937e52f908439e7fd",
            # HereLiesAz/Conveyance:.github/workflows/publish-multiplatform.yml — the whole release of
            # conveyance-core/-compose/-auditor (optional bump, GitHub Packages from macOS, tag, JitPack).
            "fcb626db662fd8d35363e93aabc259e7cbefefabb3a5529ffca0dbff68df19b9",
        },
    },
    ".github/workflows/python-package-publish.yml": {
        "name": "Python Package Publish",
        "canonical_hash": "224d0192bad804d4457d274e9a0f0860f440e467c700c366d4bf9284af0ca638",
        "generalized": True,
        "source_hashes": {
            # HereLiesAz/otherwise: docs/reviewed-sources/otherwise-publish-pypi.yml (tag push + dispatch), PyPI trusted publishing.
            "224d0192bad804d4457d274e9a0f0860f440e467c700c366d4bf9284af0ca638",
        },
    },
    ".github/workflows/node-package-publish.yml": {
        "name": "Node Package Publish",
        "canonical_hash": "70516095978d4884e183505d261e2485f1b35c7b8835e69d13a726da077ca285",
        "generalized": True,
        "source_hashes": {
            "70516095978d4884e183505d261e2485f1b35c7b8835e69d13a726da077ca285",
            "202a3be9eb627b6679ca3723e6f47d154b9c5b0703c517cf79ec7f6f5ff6c89a",
            # HereLiesAz/otherwise: docs/reviewed-sources/otherwise-publish-npm.yml (tag push + dispatch).
            "0d8787616d9f45bf57691ca5e5f434a44d8355d318c842746b29c25931332f57",
        },
    },
    ".github/workflows/desktop-package.yml": {
        "name": "Desktop Package",
        "canonical_hash": "ecaa174d3910d20491133343eb12f16cb2979108025efeced85d28a9b6e7c9b1",
        "generalized": True,
        "source_hashes": {
            "15b3989d7767c0ada488f03be48277293081de805c15290490d0795e1244d9ed",
            "ecaa174d3910d20491133343eb12f16cb2979108025efeced85d28a9b6e7c9b1",
            "acc1dc959c04a0f3c4c42f8768b3aa469dfd5a449d0a02584cb2a98641f8d14b",
            "c6251f2b6b5fe71bea894085048df9338151bc914505f23dbd5f8f37c4721190",
            "f085283d13372c3d20dfeb8e47b3fe2541f7c912f15c30547257aa22c11be7c2",
            # Guillotine release-desktop.yml as restored locally 2026-09-29 (Intel DMG, RPM, AppImage).
            "551f7087dee0c2a6b8752bbecb6e5c61baebabede5003427150faeeb52fe64f7",
        },
    },
    # Content-package sibling of azp-model-release. The repository builds many
    # .azp packages from sources it already owns, so there is no upstream model
    # to fetch and no single release asset; the only per-repository value is the
    # glob of built packages, which lives in PURPOSE_PROFILES as packages_glob.
    ".github/workflows/azp-package-release.yml": {
        "name": "AZP Package Release",
        "canonical_hash": "daa7c2c9b42632686d27a6ac2571e5ca36223fceb5a2a8e23d58f3fc2cb76a57",
        "generalized": True,
        "source_hashes": {
            # HereLiesAz/aive:.github/workflows/azp-package-release.yml — packs the
            # Azphalt Store workflow/role packages under docs/azphalt-packages/
            # into build/azp/*.azp and publishes them all to the release tag.
            "daa7c2c9b42632686d27a6ac2571e5ca36223fceb5a2a8e23d58f3fc2cb76a57",
        },
    },
    # Tests a repository's Cloudflare Worker and deploys it with Wrangler from the
    # default branch. The repository's own wrangler config names the Worker; an
    # optional purpose profile can set working_directory, node_version, install_command,
    # test_command, worker_secrets and verify_command (see the workflow header).
    ".github/workflows/cloudflare-worker-deploy.yml": {
        "name": "Cloudflare Worker Deploy",
        "canonical_hash": "bd67cc6ef566adb6cf3dbe612c38fe16bf8a93606090e8f4a8ad1cd56a8d1d4f",
        "generalized": True,
        "source_hashes": {
            # HereLiesAz/stremio-soundtrack:.github/workflows/deploy.yml — npm test,
            # then wrangler deploy on pushes to main.
            "bd67cc6ef566adb6cf3dbe612c38fe16bf8a93606090e8f4a8ad1cd56a8d1d4f",
            # HereLiesAz/illumera:.github/workflows/web-deploy.yml — tests, builds and
            # deploys web/ on pushes touching it (purpose profile below).
            "a90a3f56cdc247d4df2f4a53a7f68a18123e71759f2b88d0e5fa0bb97df18034",
            # HereLiesAz/CueDetat:.github/workflows/capture-relay-deploy.yml — tests and
            # deploys the training-capture relay in ml/capture-relay (purpose profile below).
            "cc3b3d2f63a2ff31d475af991e561c7ff8003b432b51c8b1c41a084ad82c0171",
            # HereLiesAz/azphalt:.github/workflows/deploy-storefront.yml — builds, tests and
            # deploys the azphalt.store / azphalt.org Worker in apps/storefront-worker from the
            # pnpm workspace, then verifies it on its deployment URL (purpose profile below).
            "270461827e058812404e79e1f6741b59888a5add8c36388e1e61f645a65eaf7d",
            # HereLiesAz/MeatPiety:.github/workflows/worker-deploy.yml — tests and deploys the
            # price / exchange-rate / follower-count worker in worker/ (purpose profile below).
            "da493be094cc21116b49dd988a62ba66d89c803681a5b1c7d6f3bbb5e3664a58",
            # HereLiesAz/aive:.github/workflows/relay-deploy.yml — tests and deploys the
            # remote-access relay in relay/ (purpose profile below).
            "ee3f8edad7ea0ac0b65b3c568c130a957692c7bbf94feb09c2439c50e99e67c8",
            # HereLiesAz/aive:.github/workflows/connector-deploy.yml — tests and deploys the
            # Claude connector in connector/ and sets its two Worker secrets (profile below).
            "461ba61a5837a98e8984f1c7850afb54c2fb7a9293956e982646ed815401a9ee",
            # HereLiesAz/illumera:.github/workflows/originals-deploy.yml — tests and deploys the
            # Originals addon and its cron crawler in originals/; sets TMDB_API_KEY (profile below).
            "e4fc4ab5c4a78c41bcf9b2fc94e1d7692fc8c475a08d935d608d7c30443d23f6",
        },
    },
    # Runs a repository's reviewed source generator on its own schedule and opens one reviewed pull
    # request with what it generated; merges and publishes nothing. Purpose profile: promoter
    # repository, commands, staged paths and proposal text (see the workflow header).
    ".github/workflows/reviewed-source-promotion.yml": {
        "name": "Reviewed Source Promotion",
        "canonical_hash": "ca4010a07b5d7174fde62c877348cb59078b105cf81964a57c1463983eed68c4",
        "generalized": True,
        "source_hashes": {
            # HereLiesAz/azphalt:.github/workflows/promote-searcha2a.yml (purpose profile below).
            "ca4010a07b5d7174fde62c877348cb59078b105cf81964a57c1463983eed68c4",
        },
    },
}

# Every Play app on android-release: internal and closed testing go live, open testing goes
# live and production gets a draft (existing production releases kept). Open testing and
# production are skipped, not failed, when Play does not offer them for the app yet.
# illumera's playback core is Stremio's Media3 fork, built from source into local AARs.
# The ref must match illumera's `media3` version (gradle/libs.versions.toml); a mismatch
# crashes at playback start. Bump the cache suffix whenever the ref or build script changes.
ILLUMERA_STREMIO_MEDIA_REF: Final[str] = "c1306a42981a2d8eb7c758c3d4e3001c365bc0fd"  # media3 1.11.1-stremio01
ILLUMERA_STREMIO_AARS: Final[dict[str, object]] = {
    "setup_android": True,
    "android_packages": "platform-tools",
    "shared_cache_path": "stremio-aars",
    "shared_cache_key": f"stremio-media-Linux-{ILLUMERA_STREMIO_MEDIA_REF}-v4",
    "shared_cache_trusted_save": True,
    "extra_checkout_repository": "Stremio/media",
    "extra_checkout_ref": ILLUMERA_STREMIO_MEDIA_REF,
    "extra_checkout_path": "vendor/stremio-media",
    "pre_build_command": (
        "missing=0\n"
        "for aar in lib-exoplayer-release.aar lib-decoder-av1-release.aar lib-decoder-ffmpeg-release.aar lib-decoder-iamf-release.aar lib-decoder-mpegh-release.aar; do test -s \"stremio-aars/$aar\" || missing=1; done\n"
        "if [ \"$missing\" -ne 0 ]; then chmod +x ci/build-stremio-media.sh; ./ci/build-stremio-media.sh vendor/stremio-media stremio-aars; fi\n"
        "for aar in lib-exoplayer-release.aar lib-decoder-av1-release.aar lib-decoder-ffmpeg-release.aar lib-decoder-iamf-release.aar lib-decoder-mpegh-release.aar; do test -s \"stremio-aars/$aar\" || { echo \"Missing Stremio playback artifact: $aar\" >&2; exit 1; }; cp \"stremio-aars/$aar\" \"playbackcore/libs/$aar\"; done"
    ),
}

PLAY_TRACKS: Final[list[dict[str, object]]] = [
    {"track": "internal", "status": "completed"},
    {"track": "alpha", "status": "completed"},
    {"track": "beta", "status": "completed"},
    {"track": "production", "status": "draft", "preserve_existing": True},
]

PURPOSE_PROFILES: Final[dict[str, dict[str, object]]] = {
    # Native package validation uses the existing generalized matrix executor. Pin the Linux lane to the 24.04 LTS ABI rather than the moving latest runner.
    "15b3989d7767c0ada488f03be48277293081de805c15290490d0795e1244d9ed": {"java_version":"17","use_gradle_setup":True,"version_mode":"none","cancel_in_progress":False,"release_mode":"extrusion-preview","matrix":{"include":[{"os":"ubuntu-24.04","artifact":"native-linux-deb","path":"desktopApp/build/compose/binaries/main/deb/*.deb\ndesktopApp/build/compose/binaries/main/deb/colab-worker-linux-x86_64.tar.gz","prepare":"sudo apt-get update && sudo apt-get install -y fakeroot","build":"python3 -m unittest discover -s scripts -p test_build_skintokens.py && python3 scripts/build_skintokens.py && ldd -v build/skintokens/host-install/common/libskintokens.so && ldd -v build/skintokens/host-install/common/libee_skintokens.so && ./gradlew :shared:desktopTest :desktopApp:packageDeb -PskinTokensNativeDir=../build/skintokens/host-install --stacktrace && if [ -f scripts/package_colab_worker.sh ]; then bash scripts/package_colab_worker.sh desktopApp/build/compose/binaries/main/deb/colab-worker-linux-x86_64.tar.gz; fi && if [ -f webApp/build.gradle.kts ]; then ./gradlew -p webApp jsBrowserDistribution jsBrowserTest --no-daemon --stacktrace; fi"},{"os":"macos-latest","artifact":"native-macos-arm64-dmg","path":"desktopApp/build/compose/binaries/main/dmg/*.dmg","prepare":"","build":"test \"$(uname -m)\" = arm64 && python3 scripts/build_skintokens.py && ./gradlew :desktopApp:packageDmg -PskinTokensNativeDir=../build/skintokens/host-install --stacktrace"},{"os":"macos-15-intel","artifact":"native-macos-x86_64-dmg","path":"desktopApp/build/compose/binaries/main/dmg/*.dmg","prepare":"","build":"test \"$(uname -m)\" = x86_64 && python3 scripts/build_skintokens.py && ./gradlew :desktopApp:packageDmg -PskinTokensNativeDir=../build/skintokens/host-install --stacktrace"},{"os":"windows-latest","artifact":"native-windows-msi","path":"desktopApp/build/compose/binaries/main/msi/*.msi","prepare":"","build":"python scripts/build_skintokens.py && ./gradlew.bat :desktopApp:packageMsi -PskinTokensNativeDir=../build/skintokens/host-install --stacktrace"},{"os":"ubuntu-latest","artifact":"native-android-release-unsigned-apk","path":"androidApp/build/outputs/apk/release/*-unsigned.apk","prepare":"\"$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager\" --install 'platforms;android-35' 'ndk;28.2.13676358' 'cmake;3.31.6'","build":"python3 scripts/build_skintokens.py --prepare-only && config=$(find \"$PWD/build/skintokens/json-install\" -name nlohmann_jsonConfig.cmake -print -quit) && test -n \"$config\" && ./gradlew :androidApp:assembleRelease -PeeReleaseVersionCode=\"$GITHUB_RUN_NUMBER\" \"-PskinTokensSource=$PWD/build/skintokens/runtime\" \"-PskinTokensJsonDir=$(dirname \"$config\")\" --stacktrace && python3 -c 'import glob,zipfile; p=glob.glob(\"androidApp/build/outputs/apk/release/*-unsigned.apk\"); assert len(p)==1; z=zipfile.ZipFile(p[0]); assert all(\"lib/\"+a+\"/lib\"+n+\".so\" in z.namelist() for a in (\"arm64-v8a\",\"x86_64\") for n in (\"ee_skintokens\",\"skintokens\"))'"}]}},

    # Stencil Artist: keep the GitHub APK build unchanged; enable R8 only for the Play bundle.
    # Publish to the closed alpha track only; do not update other tracks.
    "d290efe171c9d2fe5a8ed1fe2ee00c4a1447fad0f60cfe7ff26f6a9788a989c5": {"signing": "raw-jks", "java_version": "17", "google_services": "none", "inject_signing_args": True, "version_arg": "versionCode", "package_name": "com.hereliesaz.stencil_artist", "build_command": "./gradlew :androidApp:bundleRelease -PstencilPlayRelease=true --no-daemon --stacktrace", "aab_glob": "androidApp/build/outputs/bundle/release/*.aab", "mapping_file": "androidApp/build/outputs/mapping/release/mapping.txt", "publish_on_push": True, "publish_default": True, "tracks": [{"track": "internal", "status": "completed"}, {"track": "alpha", "status": "completed"}], "release_app_name": "Stencil Artist"},

    # QuicLoc keeps app/version.properties as the only Android version authority:
    # its Gradle task increments VERSION_C and VERSION_D on each bundle build.
    # Seed VERSION_D one below the shared Play/code floor so the compiled AAB
    # and the release metadata contain precisely the same versionCode.
    "ac44188d4c7565cc56dbd79c4923ba865a3fbe72084b9c6f661beb3a008e5325": {
        "signing": "raw-jks", "project_keystore_action": True,
        "signing_env_prefix": "QUICLOC", "java_version": "21",
        "google_services": "none", "package_name": "com.hereliesaz.quicloc",
        "external_versioning": True, "android_version_file": "app/version.properties",
        "build_command": 'sed -i -E "s/^VERSION_D=.*/VERSION_D=$((ANDROID_VERSION_CODE - 1))/" app/version.properties && QUICLOC_REQUIRE_SIGNING=true ./gradlew bundleRelease --no-daemon --stacktrace',
        "aab_glob": "app/build/outputs/bundle/release/*.aab",
        "mapping_file": "app/build/outputs/mapping/release/mapping.txt",
        "test_command": "./gradlew testDebugUnitTest --no-daemon --stacktrace",
        "publish_on_push": True, "publish_default": False,
        "persist_version": False,
        "tracks": [
            {"track": "internal", "status": "completed"},
            {"track": "alpha", "status": "draft", "preserve_existing": True},
            {"track": "beta", "status": "draft", "preserve_existing": True},
            {"track": "production", "status": "draft", "preserve_existing": True},
        ],
        "release_app_name": "QuicLoc",
    },
    "406ccaf4c0bda72c474888723e92296231db69a7f0b58052336064fa6295d417": {
        "signing": "raw-jks", "project_keystore_action": True,
        "signing_env_prefix": "QUICLOC", "java_version": "21",
        "google_services": "none", "package_name": "com.hereliesaz.quicloc",
        "external_versioning": True, "android_version_file": "app/version.properties",
        "build_command": 'sed -i -E "s/^VERSION_D=.*/VERSION_D=$((ANDROID_VERSION_CODE - 1))/" app/version.properties && QUICLOC_REQUIRE_SIGNING=true ./gradlew bundleRelease --no-daemon --stacktrace',
        "universal_apk_from_aab": True,
        "aab_path": "app/build/outputs/bundle/release/app-release.aab",
        "universal_apk_path": "app/build/outputs/universal/release/QuicLoc-universal.apk",
        "artifact_glob": "app/build/outputs/universal/release/*.apk",
        "mapping_file": "app/build/outputs/mapping/release/mapping.txt",
        "test_command": "./gradlew testDebugUnitTest --no-daemon --stacktrace",
        "persist_version": False, "asset_name_mode": "app-v-version",
        "app_name": "QuicLoc",
    },
    # ExtrusionExtraction: independently built Kotlin/JS static workspace.
    "d1844a01e1857f3511fc8aa6bf0f90a668d82829dbe34e58111beabfaa0bb106": {"java_version": "17", "build_command": "./gradlew -p webApp jsBrowserDistribution jsBrowserTest --no-daemon --stacktrace", "site_dir": "webApp/build/dist/js/productionExecutable"},
    # HereLiesAz/photo-unroll: Compose Multiplatform wasm build published as a PWA.
    "9bd5fb364cd651740b033f1ecb695a2d30320c49855e4d4adb8a0db0304c964a": {"java_version": "17", "build_command": "./gradlew :composeApp:wasmJsBrowserDistribution --no-daemon", "site_dir": "composeApp/build/dist/wasmJs/productionExecutable"},
    # MeatPiety (Compose Multiplatform; app module reads -PversionCode / -PversionName).
    "d6b05a5e8890cf72879a0e5347ae9f3b5b1f125e8df667ae48b0d1c9b2157a9f": {"signing": "raw-jks", "java_version": "21", "google_services": "none", "inject_signing_args": True, "version_arg": "versionCode", "package_name": "com.hereliesaz.meatpiety", "build_command": "./gradlew :app:bundleRelease --no-daemon --stacktrace", "aab_glob": "app/build/outputs/bundle/release/*.aab", "publish_on_push": True, "publish_default": True, "tracks": PLAY_TRACKS, "release_app_name": "MeatPiety"},
    "3cd23c10466cf2e39495201851059130cebe05892298fbaa7fc1f996fc910c39": {"signing": "raw-jks", "java_version": "21", "google_services": "none", "inject_signing_args": True, "build_command": "./gradlew :app:assembleRelease --no-daemon --stacktrace -PversionCode=\"$ANDROID_VERSION_CODE\" -PversionName=\"$VERSION\"", "artifact_glob": "app/build/outputs/apk/release/*.apk", "persist_version": False, "app_name": "MeatPiety"},
    # azphalt's CodeQL: its Kotlin lives in apps/storefront-cmp, not at the root, so autobuild finds
    # nothing. The desktop target and the azp verifier are compiled under the tracer on Java 17, with
    # the version frozen; the other languages need no build.
    "6649c58e422ab9b7f0b9ffcd8063f5af06360d14d60d48a054e8668342379c1d": {
        "languages": ["actions", "java-kotlin", "javascript-typescript"],
        "java_version": "17",
        "build_command": "if [ \"$LANGUAGE\" = java-kotlin ]; then cd apps/storefront-cmp && chmod +x gradlew && AZPHALT_VERSION_FROZEN=1 ./gradlew compileKotlinDesktop :azp:compileKotlin --no-daemon --no-build-cache; fi",
    },
    # azphalt's SearchA2A promotion (HereLiesAz/azphalt:.github/workflows/promote-searcha2a.yml): the
    # SearchA2A generator proposes publisher-verified agent headers as source under submissions/ for
    # review. Signed binaries are built later by azphalt's own registry-sync, so the signer must exist.
    "ca4010a07b5d7174fde62c877348cb59078b105cf81964a57c1463983eed68c4": {
        "promoter_repository": "HereLiesAz/searcha2a",
        "promoter_ref": "main",
        "promoter_path": ".searcha2a",
        "python_version": "3.12",
        "node_version": "26",
        "require_package_signing_key": True,
        "test_command": "python3 -m unittest discover -s .searcha2a/tests -p 'test_azphalt_promote.py' -v\npython3 -m unittest discover -s .searcha2a/tests -p 'test_discover.py' -v",
        "generate_command": "python3 .searcha2a/src/azphalt_promote.py --submissions submissions --max-new 12",
        "validate_command": "corepack enable\npnpm install --frozen-lockfile\npnpm --filter '@azphalt/submit-check...' build\npnpm --filter @azphalt/submit-check validate",
        "stage_paths": ["submissions/"],
        "branch": "automation/verified-a2a",
        "base_branch": "main",
        "bot_name": "Azphalt A2A Promotion Bot",
        "bot_email": "41898282+github-actions[bot]@users.noreply.github.com",
        "commit_message": "chore: propose publisher-verified A2A agent headers",
        "pr_title": "Promote publisher-verified SearchA2A agents as signed llm headers",
        "pr_body": "Automatically generated from freshly revalidated A2A Agent Cards and same-origin MIT-licensed opt-in proofs. All bundled setup scripts are deterministic and contain no publisher code. Review the source, then merge to trigger Azphalt's existing independent package/signature build and second reviewed PR. No agent execution occurs.",
    },
    # illumera desktop and TV packages (HereLiesAz/illumera:.github/workflows/desktop-release.yml).
    "7d870343f471c1c3f1a3d2e0a6712af45c74b500a3b0b32f6069ac3493eb09c0": {"serialize": False, "prepare_node_version": "22", "prepare_command": "version=\"$(node -p \"require('./desktop/package.json').version.split('.').slice(0, 2).join('.')\").${TARGET_RUN_NUMBER:-$GITHUB_RUN_NUMBER}\"\ntest -n \"$version\" || { echo \"::error::could not read desktop/package.json version\" >&2; exit 1; }\necho \"version=$version\" >> \"$GITHUB_OUTPUT\"\necho \"tag=desktop-v$version\" >> \"$GITHUB_OUTPUT\"", "matrix": {"include": [{"os": "ubuntu-latest", "node_version": "22", "artifact_name": "desktop-linux", "prepare": "sudo apt-get update && sudo apt-get install -y libwebkit2gtk-4.1-dev libayatana-appindicator3-dev librsvg2-dev patchelf", "build": "cd desktop && npm ci && npm run fetch-torrserver && npx tauri build --bundles deb,appimage", "artifact_path": "desktop/src-tauri/target/release/bundle/deb/*.deb\ndesktop/src-tauri/target/release/bundle/appimage/*.AppImage"}, {"os": "macos-latest", "node_version": "22", "artifact_name": "desktop-macos", "build": "cd desktop && npm ci && npm run fetch-torrserver && npx tauri build --bundles dmg", "artifact_path": "desktop/src-tauri/target/release/bundle/dmg/*.dmg"}, {"os": "windows-latest", "node_version": "22", "shell": "pwsh", "artifact_name": "desktop-windows", "build": "$ErrorActionPreference = 'Stop'; Set-Location desktop; npm ci; if ($LASTEXITCODE) { exit $LASTEXITCODE }; npm run fetch-torrserver; if ($LASTEXITCODE) { exit $LASTEXITCODE }; npx tauri build --bundles nsis; exit $LASTEXITCODE", "artifact_path": "desktop/src-tauri/target/release/bundle/nsis/*.exe"}, {"os": "ubuntu-latest", "node_version": "22", "artifact_name": "tv-packages", "build": "cd web && npm ci && npm run package:webos && npm run package:tizen && cd ../roku && npm ci && npm test && npm run package", "artifact_path": "web/packages/*\nroku/packages/*"}]}, "allow_partial": True, "release_when": "always", "tag_mode": "prepare-output", "force_tag": False, "prerelease": True, "title_template": "illumera desktop & TV $VERSION", "body_template": "Desktop (Windows .exe, macOS Apple-silicon .dmg, Linux .deb/.AppImage) and TV (LG webOS .ipk, unsigned Samsung Tizen .wgt, sideloadable Roku .zip) builds from commit $BUILD_SHA. The desktop app bundles TorrServer (GPL-3.0, https://github.com/YouROK/TorrServer) for torrent playback. The macOS build is unsigned: right-click the app and choose Open the first time."},
    # illumera's web app: a Vite build in web/ served as Worker static assets.
    "a90a3f56cdc247d4df2f4a53a7f68a18123e71759f2b88d0e5fa0bb97df18034": {"working_directory": "web", "test_command": "npm test && npm run build", "build_outputs": ["web/dist"], "worker_secrets": ["TRAKT_CLIENT_ID", "TRAKT_CLIENT_SECRET"]},
    # illumera's Originals addon: a Worker in originals/ (Stremio catalogs per broadcaster and streamer,
    # crawled by cron from TVmaze and TMDB; the TMDB key is forwarded to the Worker).
    "e4fc4ab5c4a78c41bcf9b2fc94e1d7692fc8c475a08d935d608d7c30443d23f6": {"working_directory": "originals", "test_command": "npm test", "worker_secrets": ["TMDB_API_KEY"]},
    # CueDetat's training-capture relay: a Worker in ml/capture-relay with its own npm test.
    "cc3b3d2f63a2ff31d475af991e561c7ff8003b432b51c8b1c41a084ad82c0171": {"working_directory": "ml/capture-relay", "test_command": "npm test"},
    # The Aive's remote-access relay and Claude connector Workers (relay/, connector/; no npm dependencies).
    "ee3f8edad7ea0ac0b65b3c568c130a957692c7bbf94feb09c2439c50e99e67c8": {"working_directory": "relay", "test_command": "npm test"},
    "461ba61a5837a98e8984f1c7850afb54c2fb7a9293956e982646ed815401a9ee": {"working_directory": "connector", "test_command": "npm test", "worker_secrets": ["CONNECTOR_KEK", "GOOGLE_CLIENT_SECRET"]},
    # MeatPiety data worker (worker/; no npm dependencies).
    "da493be094cc21116b49dd988a62ba66d89c803681a5b1c7d6f3bbb5e3664a58": {"working_directory": "worker", "test_command": "npm test", "worker_secrets": ["BLS_KEY"]},
    # azphalt's storefront Worker: a pnpm-workspace member, so it installs and builds from the repo
    # root (install_command runs in a subshell; test_command changes directory itself). The build
    # assembles the React storefront and the docs into the Worker's assets; verify-deployment.mjs
    # then checks the new version on its workers.dev URL.
    "270461827e058812404e79e1f6741b59888a5add8c36388e1e61f645a65eaf7d": {
        "working_directory": "apps/storefront-worker",
        "node_version": "24",
        "build_outputs": ["apps/storefront-worker/dist"],
        "install_command": "corepack enable && cd ../.. && pnpm install --frozen-lockfile",
        "test_command": "cd ../.. && pnpm --filter \"@azphalt/storefront-worker...\" build && pnpm --filter @azphalt/storefront-worker typecheck && pnpm --filter @azphalt/storefront-worker test && jq -e 'any(.[]; .id == \"com.hereliesaz.haive.feature-delivery\" and .kind == \"workflow\") and any(.[]; .id == \"com.hereliesaz.haive.role.ux-researcher\" and .kind == \"role\")' apps/storefront-worker/dist/catalog.json >/dev/null",
        "verify_command": "node scripts/verify-deployment.mjs \"$DEPLOYMENT_URL\"",
    },
    "2150463fc5eba564d0d1a6069b40aef1f36333d8a30d0f2cd0ec8938000a802b": {"serialize":True,"prepare_node_version":"22","prepare_command":"set -euo pipefail\ngh auth setup-git\ngit config user.name \"github-actions[bot]\"\ngit config user.email \"41898282+github-actions[bot]@users.noreply.github.com\"\n# A newer push may land after this workflow checked out the trigger commit.\n# Each retry must fetch and bump again, not rebase a stale version commit.\nfor attempt in 1 2 3 4 5; do\n  git fetch --no-tags origin \"$TARGET_REF_NAME\"\n  git checkout -B central-release FETCH_HEAD\n  version=\"$(node tools/version.mjs bump)\"\n  test -n \"$version\" || { echo \"::error::version bump produced no version\" >&2; exit 1; }\n  tag=\"v$version\"\n  if git ls-remote --exit-code --tags origin \"refs/tags/$tag\" >/dev/null 2>&1; then\n    echo \"::error::Tag $tag already exists but the branch would reuse its version\" >&2\n    exit 1\n  fi\n  git add version.properties\n  git diff --cached --quiet && { echo \"::error::version.properties did not change\" >&2; exit 1; }\n  git commit -m \"chore(version): $version [skip ci]\"\n  if git push origin \"HEAD:refs/heads/$TARGET_REF_NAME\"; then\n    git tag \"$tag\"\n    git push origin \"refs/tags/$tag\"\n    echo \"version=$version\" >> \"$GITHUB_OUTPUT\"\n    echo \"tag=$tag\" >> \"$GITHUB_OUTPUT\"\n    exit 0\n  fi\n  echo \"Branch advanced concurrently; recomputing version from the new remote head.\"\n  sleep $((attempt * 3))\ndone\necho \"::error::Could not push a unique release version after five attempts\" >&2\nexit 1","matrix":{"include":[{"os":"ubuntu-latest","java_version":"17","java_distribution":"corretto","node_version":"22","gradle":True,"artifact_name":"android-apk","prepare":"node .github/scripts/write-google-services.mjs","build":"cd apps/storefront-cmp && AZPHALT_VERSION_FROZEN=1 ./gradlew assembleDebug --no-daemon --stacktrace && cd ../.. && node .github/scripts/name-debug-apk.mjs \"$RELEASE_VERSION\" \"azphalt-store-$RELEASE_VERSION-debug.apk\"","artifact_path":"azphalt-store-*.apk"},{"os":"ubuntu-latest","java_version":"17","java_distribution":"corretto","gradle":True,"artifact_name":"desktop-linux","build":"cd apps/storefront-cmp && AZPHALT_VERSION_FROZEN=1 ./gradlew packageReleaseDistributionForCurrentOS && for f in build/compose/binaries/main-release/*/*.deb; do mv \"$f\" \"$(dirname \"$f\")/AzphaltStorefront-$RELEASE_VERSION.deb\"; done","artifact_path":"apps/storefront-cmp/build/compose/binaries/main-release/*/*.deb"},{"os":"macos-latest","java_version":"17","java_distribution":"corretto","gradle":True,"artifact_name":"desktop-macos","build":"cd apps/storefront-cmp && AZPHALT_VERSION_FROZEN=1 ./gradlew packageReleaseDistributionForCurrentOS && for f in build/compose/binaries/main-release/*/*.dmg; do mv \"$f\" \"$(dirname \"$f\")/AzphaltStorefront-$RELEASE_VERSION.dmg\"; done","artifact_path":"apps/storefront-cmp/build/compose/binaries/main-release/*/*.dmg"},{"os":"windows-latest","java_version":"17","java_distribution":"corretto","gradle":True,"shell":"pwsh","artifact_name":"desktop-windows","build":"$env:AZPHALT_VERSION_FROZEN='1'; Set-Location apps/storefront-cmp; ./gradlew packageReleaseDistributionForCurrentOS; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; Get-ChildItem build/compose/binaries/main-release/*/*.msi | ForEach-Object { Rename-Item -LiteralPath $_.FullName -NewName \"AzphaltStorefront-$env:RELEASE_VERSION.msi\" }","artifact_path":"apps/storefront-cmp/build/compose/binaries/main-release/*/*.msi"}]},"allow_partial":True,"release_when":"always","tag_mode":"prepare-output","force_tag":False,"prerelease":True,"title_template":"Azphalt $VERSION","body_template":"Every artifact built from commit $BUILD_SHA at version $VERSION. Android is the debug-signed storefront APK; desktop assets are the native Windows, macOS, and Linux installers.","rolling_tag":"latest","rolling_title":"Azphalt (Latest)"},
    "91d73e21d7385b0155e9193b8d718f1e9d3ecb5fce92401f0fc06d9bd41aadb8": {"serialize":True,"prepare_java_version":"21","prepare_gradle":True,"prepare_command":"if [ -n \"${GOOGLE_SERVICES:-}\" ]; then printf \"%s\" \"$GOOGLE_SERVICES\" > app/google-services.json; fi\ntest -n \"${KEYSTORE_RAW:-}\" || { echo \"::error::KEYSTORE_RAW is required\" >&2; exit 1; }\nprintf \"%s\" \"$KEYSTORE_RAW\" | base64 --decode > app/keystore.jks\ntest -s app/keystore.jks || { echo \"::error::decoded keystore is empty\" >&2; exit 1; }\nchmod +x gradlew\nKEYSTORE_FILE=\"$PWD/app/keystore.jks\" KEYSTORE_PASSWORD=\"$KEYSTORE_PASSWORD\" KEY_ALIAS=\"$KEY_ALIAS\" KEY_PASSWORD=\"$KEY_PASSWORD\" ./gradlew assembleRelease\nMAJOR=$(grep \"^versionMajor=\" version.properties | cut -d= -f2 | tr -d \"\\r \")\nMINOR=$(grep \"^versionMinor=\" version.properties | cut -d= -f2 | tr -d \"\\r \")\nPATCH=$(grep \"^versionPatch=\" version.properties | cut -d= -f2 | tr -d \"\\r \")\nBUILD_NUMBER=$(grep \"^versionBuild=\" version.properties | cut -d= -f2 | tr -d \"\\r \")\nversion=\"${MAJOR}.${MINOR}.${PATCH}.${BUILD_NUMBER}\"\ntag=\"latest-release-v${MAJOR}.${MINOR}\"\napk=$(find app/build/outputs/apk/release -name \"*.apk\" | head -1)\ntest -n \"$apk\" && test -s \"$apk\" || { echo \"::error::release APK missing\" >&2; exit 1; }\nmkdir -p release-artifacts\ncp \"$apk\" \"release-artifacts/Graffux-${version}-release.apk\"\necho \"version=$version\" >> \"$GITHUB_OUTPUT\"\necho \"tag=$tag\" >> \"$GITHUB_OUTPUT\"","prepare_artifact_name":"android-apk","prepare_artifact_path":"release-artifacts/*.apk","matrix":{"include":[{"os":"ubuntu-latest","java_version":"21","gradle":True,"artifact_name":"desktop-linux","prepare":"sudo apt-get update && sudo apt-get install -y fakeroot rpm","build":"chmod +x gradlew && ./gradlew :desktop:packageDeb :desktop:packageRpm","artifact_path":"desktop/build/compose/binaries/main/deb/*.deb\ndesktop/build/compose/binaries/main/rpm/*.rpm"},{"os":"windows-latest","java_version":"21","gradle":True,"shell":"pwsh","artifact_name":"desktop-windows","prepare":"if (-not (Get-Command candle.exe -ErrorAction SilentlyContinue)) { choco install wixtoolset --version=3.14.1 -y --no-progress; $wixBin = Get-ChildItem \"C:\\Program Files (x86)\\WiX Toolset*\\bin\" -Directory -ErrorAction SilentlyContinue | Select-Object -First 1; if (-not $wixBin) { throw \"WiX install failed\" }; Add-Content -Path $env:GITHUB_PATH -Value $wixBin.FullName }","build":"./gradlew.bat :desktop:packageMsi","artifact_path":"desktop/build/compose/binaries/main/msi/*.msi"}]},"allow_partial":False,"release_when":"always","tag_mode":"prepare-output","force_tag":True,"prerelease":False,"title_template":"Graffux $VERSION","body_template":"Release build from commit $BUILD_SHA — Android APK plus Linux (.deb/.rpm) and Windows (.msi) desktop builds."},
    "d8c9826d6991f1fd657934457f0a73d3e018ccbc802e0186c4b40a501d621337": {"serialize":False,"matrix":{"include":[{"os":"ubuntu-latest","java_version":"17","gradle":True,"artifact_name":"app-debug","build":"chmod +x gradlew && ./gradlew assembleDebug","artifact_path":"app/build/outputs/apk/debug/app-debug.apk"},{"os":"ubuntu-latest","python_version":"3.9","artifact_name":"pwnagotchi-raspi","prepare":"pip install pyinstaller websockets","build":"cd pwnagotchi_raspi && pyinstaller --onefile --name pwnagotchi_raspi main.py","artifact_path":"pwnagotchi_raspi/dist/pwnagotchi_raspi"}]},"allow_partial":False,"release_when":"tag","tag_mode":"target-ref","force_tag":False,"prerelease":True,"generate_notes":True,"title_template":"pwnagotchiOnAndroid $TAG","body_template":"Android debug APK and Raspberry Pi executable built from commit $BUILD_SHA."},
    "a95687c1a4f8af0ad53e5d420d557fc7237dd2f97d70d63201ac4cdff6edb6c6": {"signing":"raw-jks","signing_env_style":"release-store","java_version":"21","setup_android":True,"android_packages":"platform-tools","shared_cache_path":"stremio-aars","shared_cache_key":"stremio-media-Linux-c1306a42981a2d8eb7c758c3d4e3001c365bc0fd-v4","shared_cache_trusted_save":True,"extra_checkout_repository":"Stremio/media","extra_checkout_ref":"c1306a42981a2d8eb7c758c3d4e3001c365bc0fd","extra_checkout_path":"vendor/stremio-media","google_services":"none","package_name":"com.hereliesaz.illumera","pre_build_command":"missing=0\nfor aar in lib-exoplayer-release.aar lib-decoder-av1-release.aar lib-decoder-ffmpeg-release.aar lib-decoder-iamf-release.aar lib-decoder-mpegh-release.aar; do test -s \"stremio-aars/$aar\" || missing=1; done\nif [ \"$missing\" -ne 0 ]; then chmod +x ci/build-stremio-media.sh; ./ci/build-stremio-media.sh vendor/stremio-media stremio-aars; fi\nfor aar in lib-exoplayer-release.aar lib-decoder-av1-release.aar lib-decoder-ffmpeg-release.aar lib-decoder-iamf-release.aar lib-decoder-mpegh-release.aar; do test -s \"stremio-aars/$aar\" || { echo \"Missing Stremio playback artifact: $aar\" >&2; exit 1; }; cp \"stremio-aars/$aar\" \"playbackcore/libs/$aar\"; done\nBASE=$(grep -oP 'versionName\\s*=.*?:\\s*\"\\K[^\"]+' app/build.gradle.kts | head -1)\ntest -n \"$BASE\" || { echo \"Could not resolve base versionName\" >&2; exit 1; }\nMAJOR_MINOR=$(printf '%s\\n' \"$BASE\" | grep -oP '^\\d+\\.\\d+')\ntest -n \"$MAJOR_MINOR\" || { echo \"Invalid base versionName: $BASE\" >&2; exit 1; }\nRELEASE_VERSION_NAME=\"${MAJOR_MINOR}.${TARGET_RUN_NUMBER}\"\nRELEASE_VERSION_CODE=\"$((TARGET_RUN_NUMBER * 100 + VERSION_BUILD))\"\necho \"RELEASE_VERSION_NAME=$RELEASE_VERSION_NAME\" >> \"$GITHUB_ENV\"\necho \"RELEASE_VERSION_CODE=$RELEASE_VERSION_CODE\" >> \"$GITHUB_ENV\"","build_command":"./gradlew :app:testDebugUnitTest :app:lintRelease :app:assembleRelease :app:bundlePlay --no-daemon --stacktrace -PversionNameOverride=\"$RELEASE_VERSION_NAME\" -PversionCodeOverride=\"$RELEASE_VERSION_CODE\"","aab_glob":"app/build/outputs/bundle/play/*.aab","apk_glob":"app/build/outputs/apk/release/*.apk","publish_on_push":True,"publish_default":True,"persist_version":False,"tracks":[{"track":"internal","status":"completed"},{"track":"alpha","status":"draft","preserve_existing":True,"name":"illumera $RELEASE_VERSION_NAME"}],"github_built_release_always":True,"github_built_release_tag_env":"RELEASE_VERSION_NAME","github_built_release_include_aab":False,"github_built_release_checksum":True,"github_built_release_changes":True,"release_app_name":"illumera"},
    "b97bd64bdcefbb35d0e33cd76c966052f13342e26a4e5fcdf1650a95cb994b0e": {"signing":"raw-jks","signing_env_style":"release-store","java_version":"21","setup_android":True,"android_packages":"platform-tools","google_services":"none","package_name":"com.hereliesaz.illumera","build_command":"./gradlew :app:testDebugUnitTest :app:lintRelease :app:assembleRelease :app:bundlePlay --no-daemon --stacktrace -PversionNameOverride=\"$VERSION\" -PversionCodeOverride=\"$ANDROID_VERSION_CODE\"","aab_glob":"app/build/outputs/bundle/play/*.aab","apk_glob":"app/build/outputs/apk/release/*.apk","publish_on_push":True,"publish_default":True,"persist_version":False,"tracks":[{"track":"internal","status":"completed"},{"track":"alpha","status":"draft","preserve_existing":True,"name":"illumera $VERSION"}],"github_built_release_always":True,"github_built_release_tag_env":"VERSION","github_built_release_include_aab":False,"github_built_release_checksum":True,"github_built_release_changes":True,"release_app_name":"illumera"},
    "57c23f2489e4e00b40c10a98d12610d6f95b36b66ee7a242236be21f3058a114": {"tool": "maven", "java_version": "17", "tag_mode": "target-ref", "build_command": "mvn package", "files": ["jbox2d-library/target/jbox2d-library-*.jar", "jbox2d-testbed/target/jbox2d-testbed-*-jar-with-dependencies.jar"], "generate_notes": False},
    "3ee242e7f4214889ba314e70ef51aec8553ec25bfe5965b9bfb7a89ea08e4a9d": {"tool": "python", "python_version": "3.11", "tag_mode": "computed", "version_command": "python3 tools/next_version.py", "tag_prefix": "v", "version_env": "AZRIENOCH_VERSION", "install_command": "pip install -r requirements.txt", "build_command": "python3 -m tools.designspace_build", "files": ["fonts/variable/Azrienoch-VF.ttf", "fonts/variable/Azrienoch-VF.woff2"], "release_name_prefix": "Azrienoch", "title_include_sha": True, "generate_notes": True},
    "825e6e5a5cbc7d80f2854e239557599c354131b24dee94d3c14b806f640ce98b": {"signing": "pem-chain", "java_version": "21", "google_services": "none", "build_command": "./gradlew :androidApp:assembleRelease :androidApp:bundleRelease --no-daemon", "aab_glob": "androidApp/build/outputs/bundle/release/*.aab", "apk_glob": "androidApp/build/outputs/apk/release/*.apk", "package_name": "com.hereliesaz.morphont", "signing_env_prefix": "MORPHONT", "publish_on_push": False, "publish_default": False, "tracks_from_inputs": True, "persist_version": False, "github_built_release_on_tag": True, "release_app_name": "Morphont"},
    "6f25a5f112d324c4bb19236302c860917f1e65e984e919e778afdd634a97336d": {"kind": "gradle", "java_version": "17", "command": "./gradlew assembleDebug", "report_path": "app/build/outputs/apk/debug/app-debug.apk", "report_when": "always", "retention_days": 7},
    "1606a824a8bd29eb3c6dbd9ca74f88692ee0abd248e910d9a1ee69acb279766c": {"kind": "flutter", "java_version": "17", "flutter_version": "3.16.0", "command": "flutter pub get\nflutter build apk --debug\nVERSION=$(grep '^version:' pubspec.yaml | head -n 1 | sed 's/^version:[[:space:]]*//' | tr -d '\\r ')\nif [ -z \"$VERSION\" ]; then VERSION=1.0.0; fi\nmv build/app/outputs/flutter-apk/app-debug.apk \"build/app/outputs/flutter-apk/IDEaz-$VERSION-debug.apk\"", "report_path": "build/app/outputs/flutter-apk/IDEaz-*-debug.apk", "report_when": "always", "retention_days": 7},
    "968458e29535134b77927dbc8ec6c653ad070e0b6e9cd30f7ac9063544eb14e9": {"tool": "maven", "java_version": "17", "publish_command": "mvn --batch-mode deploy"},
    "03e2f1e420d12d9cc0a7cdbd64594ac76c6f5025b064f43083b57b0714cf087a": {"tool": "gradle", "java_version": "21", "jitpack": True, "build_command": "./gradlew assemble", "publish_command": "./gradlew publish"},
    # HereLiesAz/convey: publishes EVERY publication (root kotlinMultiplatform, android release,
    # desktop jvm, wasmJs) to https://maven.pkg.github.com/HereLiesAz/convey as version = the
    # commit's short SHA. The original source published only kotlinMultiplatform + wasmJs, which
    # left consumers' desktop/android variants (compose.conveyance:convey-desktop:<sha>) missing.
    # Linux runner: the iosArm64/iosSimulatorArm64 targets are disabled off macOS, so their
    # publications are not created and not published. convey/build.gradle.kts reads the
    # GitHubPackages credentials from GITHUB_ACTOR/GITHUB_TOKEN; TOKEN is the environment's GH_TOKEN.
    "7cb4966f3c65cc1ad094c9d7357912b4a804331f538fd349abc13d7017b4093b": {"tool":"gradle","java_version":"21","publication_version_input":True,"publish_command":"chmod +x gradlew\nexport GITHUB_ACTOR=\"$USERNAME\" GITHUB_TOKEN=\"$TOKEN\" GH_TOKEN=\"$TOKEN\"\n./gradlew :conveyance-core:desktopTest :conveyance-compose:desktopTest -PpublicationVersion=\"$RELEASE_VERSION\"\n./gradlew :conveyance-core:publishAllPublicationsToGitHubPackagesRepository :conveyance-compose:publishAllPublicationsToGitHubPackagesRepository -PpublicationVersion=\"$RELEASE_VERSION\""},
    "998889580873f8e8b9c8a87a9af03e19bcbbed0660d90ec3205e1b2830e3ba5c": {"tool":"gradle","java_version":"21","publication_version_input":True,"publish_command":"chmod +x gradlew\nexport GITHUB_ACTOR=\"$USERNAME\" GITHUB_TOKEN=\"$TOKEN\" GH_TOKEN=\"$TOKEN\"\n./gradlew desktopTest -PpublicationVersion=\"$RELEASE_VERSION\"\n./gradlew publishAllPublicationsToGitHubPackagesRepository -PpublicationVersion=\"$RELEASE_VERSION\""},
    # HereLiesAz/Conveyance: one run is the whole release. The version is `version=` in
    # version.properties (major.minor.patch, the Maven and JitPack version, so not the four-part
    # contract: the repository is listed in sync_repository.SELF_VERSIONED_REPOSITORIES). A push to
    # main that changes the file releases its value; a dispatch with bump=patch|minor|major first
    # commits the next value to main ([skip ci]). Already tagged = already released: nothing runs.
    # macOS: the only host that builds conveyance-core's iOS klibs; a Linux publish would leave the
    # module metadata advertising iOS variants that were never uploaded. TOKEN is GH_TOKEN, as for convey.
    "fcb626db662fd8d35363e93aabc259e7cbefefabb3a5529ffca0dbff68df19b9": {"tool":"gradle","java_version":"21","runs_on":"macos-latest","timeout_minutes":120,"setup_android":True,"android_packages":"platforms;android-37.0 build-tools;37.0.0","release":{"version_file":"version.properties","version_key":"version","tag_prefix":"","branch":"main","bump_input":"bump","jitpack":["com.github.HereLiesAz.Conveyance:conveyance-core","com.github.HereLiesAz.Conveyance:conveyance-compose","com.github.HereLiesAz.Conveyance:conveyance-auditor"]},"publish_command":"chmod +x gradlew\nexport GITHUB_ACTOR=\"$USERNAME\" GITHUB_TOKEN=\"$TOKEN\" GH_TOKEN=\"$TOKEN\"\n./gradlew :conveyance-core:desktopTest :conveyance-compose:desktopTest :conveyance-auditor:test -PpublicationVersion=\"$RELEASE_VERSION\" --stacktrace\n./gradlew :conveyance-core:publishAllPublicationsToGitHubPackagesRepository :conveyance-compose:publishAllPublicationsToGitHubPackagesRepository :conveyance-auditor:publishAllPublicationsToGitHubPackagesRepository -PpublicationVersion=\"$RELEASE_VERSION\" --stacktrace"},
    "215e8d0a4edb6b84b3bb8540240e82560de074b24b06b424da07771c49b06bc7": {"tool": "gradle", "java_version": "21", "publish_command": "chmod +x gradlew\nGITHUB_ACTOR=\"$USERNAME\" GITHUB_TOKEN=\"$TOKEN\" ./gradlew :convey:publishAllPublicationsToGitHubPackagesRepository -PconveyVersion=\"$(git rev-parse --short HEAD)\" --no-daemon --stacktrace"},
    # azphalt's PR/push CI: builds and tests the pnpm workspace (Node 24, pnpm via corepack), fails on
    # drifted conformance fixtures, then builds the Compose storefront (Wasm, Android) and runs the
    # shared-model and Kotlin .azp verifier tests. FROZEN: CI never bumps version.properties.
    "37131af38d354a990188382a11ac85f23a67e4e72d054eb32b614b7ca17a6a61": {
        "kind": "node",
        "node_version": "24",
        "java_version": "17",
        "version_frozen": "1",
        "command": "corepack enable\npnpm install --frozen-lockfile\npnpm build\npnpm test\npnpm fixtures\ngit add -N conformance/fixtures\ngit diff --exit-code -- conformance/fixtures\nnode .github/scripts/write-google-services.mjs\n( cd apps/storefront-cmp && chmod +x gradlew && ./gradlew wasmJsBrowserDistribution --no-daemon --stacktrace && ./gradlew assembleDebug --no-daemon --stacktrace && ./gradlew desktopTest --no-daemon --stacktrace && ./gradlew :azp:test --no-daemon --stacktrace )",
    },
    "b662b29aa007235e906bac5ae76e05b1f0573f4599f76125dfbeda4acfd89864": {
        "kind": "gradle",
        "java_version": "21",
        "timeout_minutes": 45,
        "command": "./gradlew desktopTest --stacktrace\n./gradlew compileKotlinJs compileKotlinWasmJs assembleAndroidMain --stacktrace",
        "report_path": "build/reports/tests/",
        "report_when": "always",
        "retention_days": 7,
    },
    "60c8cb4ab8364f08369e2fae3b9a8322825d0a596405966da26a7889e98501a8": {
        "kind": "gradle",
        "java_version": "21",
        "setup_android": True,
        "android_packages": "platforms;android-37.0 platforms;android-37.1 build-tools;37.0.0",
        "command": "./gradlew detekt",
        "snyk": True,
    },
    "70516095978d4884e183505d261e2485f1b35c7b8835e69d13a726da077ca285": {"mode": "simple", "node_version": "22", "registry_url": "https://npm.pkg.github.com", "scope": "@HereLiesAz", "token": "github", "working_directory": "aznavrail-react", "prepare_command": "corepack enable && yarn install", "build_command": "yarn build", "publish_command": "npm publish"},
    "202a3be9eb627b6679ca3723e6f47d154b9c5b0703c517cf79ec7f6f5ff6c89a": {"mode": "changesets", "node_version": "22", "registry_url": "https://registry.npmjs.org", "scope": "", "token": "npm", "working_directory": ".", "prepare_command": "corepack enable && npm install -g npm@10 && pnpm install --frozen-lockfile", "version_command": "pnpm run version", "publish_command": "pnpm run release", "version_branch": "changeset-release/main", "version_pr_title": "chore: version packages", "fallback_publish_script": "scripts/publish-staged.sh", "fallback_promote_script": "scripts/promote-latest.sh", "fallback_promote": True, "fallback_stage_size": "5", "fallback_stage_cooldown": "120", "fallback_call_cooldown": "30", "fallback_staging_tag": "staging"},
    # HereLiesAz/otherwise: two npm packages (data incl. SWOW, then engine), data first (scripts/publish-npm.sh skips versions already published).
    # The engine is the Kotlin library compiled to ES modules, so the prepare step builds it with the Gradle wrapper.
    "0d8787616d9f45bf57691ca5e5f434a44d8355d318c842746b29c25931332f57": {"mode": "simple", "node_version": "22", "java_version": "21", "registry_url": "https://registry.npmjs.org", "scope": "@hereliesaz", "token": "npm", "working_directory": ".", "prepare_command": "python3 scripts/build_data_packages.py && bash scripts/kotlin-check.sh && node scripts/build-engine.mjs", "publish_command": "bash scripts/publish-npm.sh"},
    # HereLiesAz/otherwise: PyPI trusted publishing, dependencies first (the data package carries SWOW since 0.2.1).
    "224d0192bad804d4457d274e9a0f0860f440e467c700c366d4bf9284af0ca638": {"python_version": "3.12", "working_directory": ".", "prepare_command": "python3 scripts/build_data_packages.py", "package_dirs": ["dist/python/otherwise-engine-data", "python"], "trusted_publishing": True, "index_url": "https://upload.pypi.org/legacy/", "host": "pypi.org"},
    # HereLiesAz/otherwise: Kotlin Multiplatform engine and its JVM data artifact to GitHub Packages. JitPack builds the tag itself.
    "2c2dd91424df209158b4f7d54dc3d861840d0fbdd03a3db937e52f908439e7fd": {"tool": "gradle", "java_version": "21", "jitpack": True, "build_command": "cd kotlin && ./gradlew --no-daemon jvmTest", "publish_command": "chmod +x kotlin/gradlew\nexport GITHUB_ACTOR=\"$USERNAME\" GITHUB_TOKEN=\"$TOKEN\"\ncd kotlin && ./gradlew --no-daemon publishAllPublicationsToGitHubPackagesRepository -PpublicationVersion=\"${GITHUB_REF_NAME#v}\""},
    "ecaa174d3910d20491133343eb12f16cb2979108025efeced85d28a9b6e7c9b1": {"java_version":"21","use_gradle_setup":False,"version_mode":"fixed","fixed_version":"1.0.0","cancel_in_progress":True,"release_mode":"none","matrix":{"include":[{"os":"ubuntu-latest","artifact":"hashkitty-linux-installer","path":"installer_output/*.deb","prepare":"sudo apt-get update && sudo apt-get install -y fakeroot","build":"cd hashkitty-java && chmod +x gradlew && ./gradlew clean installDist; cd ..; printf 'main-class=hashkitty.java.server.ServerApp\\n' > server.properties; \"$JAVA_HOME/bin/jpackage\" --name hashkitty --input hashkitty-java/app/build/install/app/lib --main-jar app.jar --main-class hashkitty.java.App --app-version \"$DESKTOP_VERSION\" --dest installer_output --type deb --add-launcher server=server.properties --java-options '-Djava.library.path=$APPDIR' --verbose"},{"os":"windows-latest","artifact":"hashkitty-windows-installer","path":"installer_output/*.exe","prepare":"","build":"cd hashkitty-java && ./gradlew clean installDist; cd ..; printf 'main-class=hashkitty.java.server.ServerApp\\n' > server.properties; \"$JAVA_HOME/bin/jpackage\" --name hashkitty --input hashkitty-java/app/build/install/app/lib --main-jar app.jar --main-class hashkitty.java.App --app-version \"$DESKTOP_VERSION\" --dest installer_output --type exe --win-dir-chooser --win-menu --win-shortcut --add-launcher server=server.properties --verbose"}]}},
    "acc1dc959c04a0f3c4c42f8768b3aa469dfd5a449d0a02584cb2a98641f8d14b": {"java_version":"21","use_gradle_setup":True,"version_mode":"none","cancel_in_progress":True,"release_mode":"none","matrix":{"include":[{"os":"ubuntu-latest","artifact":"desktop-linux-deb","path":"desktop/build/compose/binaries/main/deb/*.deb","prepare":"","build":"chmod +x gradlew && ./gradlew :desktop:packageDeb --build-cache --stacktrace"},{"os":"macos-latest","artifact":"desktop-macos-dmg","path":"desktop/build/compose/binaries/main/dmg/*.dmg","prepare":"","build":"chmod +x gradlew && ./gradlew :desktop:packageDmg --build-cache --stacktrace"},{"os":"windows-latest","artifact":"desktop-windows-msi","path":"desktop/build/compose/binaries/main/msi/*.msi","prepare":"","build":"./gradlew :desktop:packageMsi --build-cache --stacktrace"}]}},
    "c6251f2b6b5fe71bea894085048df9338151bc914505f23dbd5f8f37c4721190": {"java_version":"21","use_gradle_setup":True,"version_mode":"none","cancel_in_progress":False,"release_mode":"guillotine","release_title":"","release_body":"Guillotine desktop installers. Unsigned builds: on macOS use Open from the context menu; on Windows use More info → Run anyway if SmartScreen blocks the installer; on Linux install the downloaded .deb with apt.","matrix":{"include":[{"os":"ubuntu-latest","artifact":"guillotine-desktop-linux-deb","path":"desktop/build/compose/binaries/main/deb/*.deb","prepare":"","build":"chmod +x gradlew && ./gradlew :desktop:packageDeb --build-cache --stacktrace"},{"os":"macos-latest","artifact":"guillotine-desktop-macos-dmg","path":"desktop/build/compose/binaries/main/dmg/*.dmg","prepare":"","build":"chmod +x gradlew && ./gradlew :desktop:packageDmg --build-cache --stacktrace"},{"os":"windows-latest","artifact":"guillotine-desktop-windows-msi","path":"desktop/build/compose/binaries/main/msi/*.msi","prepare":"","build":"./gradlew :desktop:packageMsi --build-cache --stacktrace"}]}},
    # Guillotine desktop matrix after the 2026-09-29 local restore: adds RPM, AppImage and an Intel DMG.
    "551f7087dee0c2a6b8752bbecb6e5c61baebabede5003427150faeeb52fe64f7": {"java_version": "21", "use_gradle_setup": True, "version_mode": "none", "cancel_in_progress": False, "release_mode": "guillotine", "release_title": "", "release_body": "Guillotine desktop installers. Unsigned builds: on macOS pick -arm64 for Apple Silicon or -x86_64 for Intel, then use Open from the context menu; on Windows use More info → Run anyway if SmartScreen blocks the installer; on Linux install the .deb with apt or the .rpm with dnf, or chmod +x the AppImage and run it.", "matrix": {"include": [{"os": "ubuntu-latest", "artifact": "guillotine-desktop-linux-deb", "path": "desktop/build/compose/binaries/main/deb/*.deb", "prepare": "", "build": "chmod +x gradlew && ./gradlew :desktop:packageDeb --build-cache --stacktrace"}, {"os": "ubuntu-latest", "artifact": "guillotine-desktop-linux-rpm", "path": "desktop/build/compose/binaries/main/rpm/*.rpm", "prepare": "sudo apt-get update && sudo apt-get install -y rpm", "build": "chmod +x gradlew && ./gradlew :desktop:packageRpm --build-cache --stacktrace"}, {"os": "ubuntu-latest", "artifact": "guillotine-desktop-linux-appimage", "path": "desktop/build/dist/*.AppImage", "prepare": "", "build": "chmod +x gradlew && ./gradlew :desktop:packageAppImage --build-cache --stacktrace && APPIMAGETOOL_URL=https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage APPIMAGETOOL_SHA256=a6d71e2b6cd66f8e8d16c37ad164658985e0cf5fcaa950c90a482890cb9d13e0 bash desktop/packaging/build-appimage.sh"}, {"os": "macos-latest", "artifact": "guillotine-desktop-macos-dmg-arm64", "path": "desktop/build/dist/*.dmg", "prepare": "", "build": "chmod +x gradlew && ./gradlew :desktop:packageDmg --build-cache --stacktrace && mkdir -p desktop/build/dist && for f in desktop/build/compose/binaries/main/dmg/*.dmg; do cp \"$f\" \"desktop/build/dist/$(basename \"$f\" .dmg)-arm64.dmg\"; done"}, {"os": "macos-15-intel", "artifact": "guillotine-desktop-macos-dmg-x86_64", "path": "desktop/build/dist/*.dmg", "prepare": "", "build": "chmod +x gradlew && ./gradlew :desktop:packageDmg --build-cache --stacktrace && mkdir -p desktop/build/dist && for f in desktop/build/compose/binaries/main/dmg/*.dmg; do cp \"$f\" \"desktop/build/dist/$(basename \"$f\" .dmg)-x86_64.dmg\"; done"}, {"os": "windows-latest", "artifact": "guillotine-desktop-windows-msi", "path": "desktop/build/compose/binaries/main/msi/*.msi", "prepare": "", "build": "./gradlew :desktop:packageMsi --build-cache --stacktrace"}]}},
    "f085283d13372c3d20dfeb8e47b3fe2541f7c912f15c30547257aa22c11be7c2": {"java_version":"21","use_gradle_setup":True,"version_mode":"mcpserved","cancel_in_progress":True,"release_mode":"mcpserved","release_title":"","release_body":"Native desktop installers for Windows, macOS, and Linux.","matrix":{"include":[{"os":"ubuntu-latest","artifact":"mcpserved-desktop-linux","path":"dist/*","prepare":"sudo apt-get update && sudo apt-get install -y fakeroot binutils rpm","build":"chmod +x ./gradlew || true; ./gradlew :desktop:packageDistributionForCurrentOS -PdesktopPackageVersion=\"$DESKTOP_VERSION\" --stacktrace; mkdir -p dist; find desktop/build/compose/binaries/main -type f \\( -name '*.dmg' -o -name '*.msi' -o -name '*.exe' -o -name '*.deb' -o -name '*.rpm' \\) -exec cp {} dist/ \\;; ls -la dist"},{"os":"macos-latest","artifact":"mcpserved-desktop-macos","path":"dist/*","prepare":"","build":"chmod +x ./gradlew || true; ./gradlew :desktop:packageDistributionForCurrentOS -PdesktopPackageVersion=\"$DESKTOP_VERSION\" --stacktrace; mkdir -p dist; find desktop/build/compose/binaries/main -type f \\( -name '*.dmg' -o -name '*.msi' -o -name '*.exe' -o -name '*.deb' -o -name '*.rpm' \\) -exec cp {} dist/ \\;; ls -la dist"},{"os":"windows-latest","artifact":"mcpserved-desktop-windows","path":"dist/*","prepare":"","build":"chmod +x ./gradlew || true; ./gradlew :desktop:packageDistributionForCurrentOS -PdesktopPackageVersion=\"$DESKTOP_VERSION\" --stacktrace; mkdir -p dist; find desktop/build/compose/binaries/main -type f \\( -name '*.dmg' -o -name '*.msi' -o -name '*.exe' -o -name '*.deb' -o -name '*.rpm' \\) -exec cp {} dist/ \\;; ls -la dist"}]}},
    "e6dc8ef902c25e4c1b5dfcc338526e617afb9e104fb1cadbaac740ab7b259d3e": {"signing": "project", "java_version": "17", "google_services": "none", "build_command": "./gradlew assembleDebug", "artifact_glob": "app/build/outputs/apk/debug/*.apk", "persist_version": False, "version_mode": "major-minor-run-count", "asset_name_mode": "preserve", "move_tag": False, "prerelease": True, "release_notes_mode": "changelog", "app_name": "ReUp"},
    "e9283d745ed6350a22feee09c1d3c1e59f63c1a284fb889d28e735671eb865b5": {"signing": "pem-chain", "java_version": "21", "google_services": "none", "build_command": "./gradlew clean assembleRelease -PversionBuild=$RUN_NUMBER -PversionName=1.3.0.$RUN_NUMBER", "artifact_glob": "app/build/outputs/apk/release/*.apk", "persist_version": False, "version_mode": "run-number-base", "base_version": "1.3.0", "fixed_tag": "v1.3-debug", "asset_name_mode": "app-v-version", "move_tag": True, "prerelease": True, "wrapper_validation": True, "keystore_output": "app/release.keystore", "gradle_properties": ["org.gradle.jvmargs=-Xmx3072m", "android.useAndroidX=true"], "app_name": "Cue-Detat"},
    "67ce04785215b3aacb24ff9d7703d6e87bfed3aacdf4ab3bd780540c47bb18cb": {"signing": "project", "java_version": "21", "google_services": "none", "build_command": "./gradlew assembleRelease", "artifact_glob": "app/build/outputs/apk/release/*.apk", "persist_version": False, "version_mode": "source-tag", "asset_name_mode": "preserve", "move_tag": False, "prerelease": False},
    "f74f4d32dcd258fd1e13fccce422b3900ce7eb50cfbd20e31a5dc9848f179348": {"signing": "pem-chain", "chain_secret": "KEYSTORE_CHAIN", "java_version": "17", "inject_signing_args": True, "google_services": "raw", "build_command": "./gradlew assembleGithubRelease", "artifact_glob": "app/build/outputs/apk/github/release/*.apk", "mapping_file": "app/build/outputs/mapping/githubRelease/mapping.txt", "persist_version": True, "app_name": "Guillotine"},
    "b0ef23a564e122b032f710d57a50a0d08fa49b142386df869c99f960f4e5be8b": {"build_mode": "jekyll", "local_dir": "./_site/", "remote_dir": "/app", "ssl_verify_off": True},
    "961e61bc138f682e09cad9b4318e0b44ca82719e751bda9b3594acc1b7937c27": {"build_mode": "node", "local_dir": "./webpage/dist/", "remote_dir": "/qard", "ssl_verify_off": True},
    "31afe4d12a10ef30e8475e959100df371e0384d5af5dab8b41feb42fa1758291": {"build_mode": "none", "local_dir": "./docs/", "remote_dir": "/guillotine", "ssl_verify_off": True},
    "aab5ef3d85c2ac59d48c828207dbb273c22eacfc9d84e3f28faa96e44eb78a05": {"build_mode": "none", "local_dir": "./docs/", "remote_dir": "/app", "ssl_verify_off": False},
    "8b42bbc29b2f1b8ab416a72cd6b2ed04c37811d4ec358ea24c5a4640773474fc": {"build_mode": "jekyll", "local_dir": "./_site/", "remote_dir": "/graffitixr", "ssl_verify_off": True},
    "441264e5b5c2542d4213fa4b25dc3c4eaf061a4ea8b2cd64ebe4dba0aed61d84": {"signing": "pem-chain", "pem_legacy": True, "google_services": "raw", "build_command": "./gradlew bundleRelease --build-cache", "aab_glob": "app/build/outputs/bundle/release/*.aab", "version_mode": "git-count", "version_arg": "versionBuild", "inject_signing_args": True, "publish_on_push": False, "tracks_from_inputs": True, "publish_default": True, "persist_version": False, "ad_id_check": True, "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "github_release_after_play": "manual", "release_version_scheme": "legacy-blame", "release_app_name": "LogKitty"},
    # LogKitty play-publish.yml, dispatch-only revision: same profile as the push-triggered original above.
    "df112d8b1aca0ce4becf377934ec040932583ee15d96862684ef6fab81e06d81": {"signing": "pem-chain", "pem_legacy": True, "google_services": "raw", "build_command": "./gradlew bundleRelease --build-cache", "aab_glob": "app/build/outputs/bundle/release/*.aab", "version_mode": "git-count", "version_arg": "versionBuild", "inject_signing_args": True, "publish_on_push": False, "tracks_from_inputs": True, "publish_default": True, "persist_version": False, "ad_id_check": True, "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "github_release_after_play": "manual", "release_version_scheme": "legacy-blame", "release_app_name": "LogKitty"},
    "d469abed7144cbed30feaf51455bdc0bc039b6bb9978968ff5a534d361e31828": {"signing": "pem-chain", "pem_legacy": True, "google_services": "none", "build_command": "./gradlew bundleRelease --build-cache", "aab_glob": "app/build/outputs/bundle/release/*.aab", "version_mode": "git-count", "version_arg": "versionBuild", "inject_signing_args": True, "publish_on_push": True, "tracks_from_csv_input": True, "publish_default": False, "persist_version": False, "test_command": "./gradlew testDebugUnitTest --build-cache", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "push_tracks": [{"track": "internal", "status": "completed"}, {"track": "alpha", "status": "completed"}], "github_release_after_play": "manual", "release_version_scheme": "legacy-blame"},
    "9f62916fd29cb8ceed1a342fe12a5e7d3edeea9b81603064406163ed81453127": {"signing": "pem-chain", "build_command": "./gradlew bundlePlay", "aab_glob": "app/build/outputs/bundle/play/*.aab", "version_mode": "git-count", "version_arg": "versionBuild", "inject_signing_args": True, "tracks_from_inputs": True, "publish_default": False, "persist_version": False},
    "09adb91f6846d345ebb261ae428ad9412bfbfac6fe1d1192a726b84546b46928": {"signing": "pem-chain", "google_services": "raw", "build_command": "./gradlew bundlePlayRelease", "aab_glob": "app/build/outputs/bundle/playRelease/*.aab", "inject_signing_args": True, "persist_version": False, "live_rollout_draft_fallback": True, "package_name": "com.hereliesaz.theguillotine", "play_version_floor": True, "pre_build_command": "test -n \"${PLAY_HIGHEST_VERSION_CODE:-}\" && sed -i -E \"s/^versionBuild=.*/versionBuild=${PLAY_HIGHEST_VERSION_CODE}/\" version.properties && grep -qx \"versionBuild=${PLAY_HIGHEST_VERSION_CODE}\" version.properties"},
    # HereLiesAz/morphont (Compose Multiplatform; Android module :androidApp). Upload key stored as
    # KEYSTORE_PRIVATE + KEYSTORE_CHAIN in the morphont environment. R8 is on, so mapping.txt exists.
    # Shared code reads HereLiesAz/convey from GitHub Packages with GH_TOKEN.
    "00b778f4976e1d25ba89bec60971e5ff4031a5df976534ef0d2dfd8aa36b33ed": {"signing": "pem-chain", "java_version": "21", "google_services": "none", "inject_signing_args": True, "package_name": "com.hereliesaz.morphont", "build_command": "./gradlew :androidApp:bundleRelease --no-daemon --stacktrace", "aab_glob": "androidApp/build/outputs/bundle/release/*.aab", "mapping_file": "androidApp/build/outputs/mapping/release/mapping.txt", "publish_on_push": True, "publish_default": True, "tracks": PLAY_TRACKS, "release_app_name": "Morphont"},
    "f87217b6361c35b08c3530b79a0ba8ed2114ade622e2aaf173fc1c0db79989ca": {"signing": "raw-jks", "java_version": "21", "setup_android": True, "android_packages": "platforms;android-37.0 build-tools;36.0.0", "google_services": "none", "inject_signing_args": True, "package_name": "com.hereliesaz.rifling", "build_command": "./gradlew :app:assembleRelease --no-daemon --stacktrace", "artifact_glob": "app/build/outputs/apk/release/*.apk", "app_name": "Rifling"},
    "28da03bee80979b975e8dd8f5d9d278de59957a9b31e665638038b1bd48f426d": {"signing": "raw-jks", "java_version": "21", "setup_android": True, "android_packages": "platforms;android-37.0 build-tools;36.0.0", "google_services": "none", "inject_signing_args": True, "package_name": "com.hereliesaz.rifling", "build_command": "./gradlew :app:assembleRelease --no-daemon --stacktrace", "artifact_glob": "app/build/outputs/apk/release/*.apk", "app_name": "Rifling", "smoke_test": True},
    "dd64a91405ca854bee21af8fd26a5a6dbef71c7e74257e368510ba31c13f24a3": {"signing": "raw-jks", "java_version": "17", "setup_android": True, "android_packages": "platforms;android-36 build-tools;36.0.0", "inject_signing_args": False, "build_command": "cd android && chmod +x gradlew && ./gradlew --no-daemon :app:assembleRelease -PversionCodeOverride=\"$ANDROID_VERSION_CODE\" -PversionNameOverride=\"$VERSION\"", "artifact_glob": "android/app/build/outputs/apk/release/*.apk", "app_name": "Infinite Prompts", "prerelease": True},
    "ecf7abccfbe523d0ebf901d4f64f7cfb462532f16a7b8b49daff5b53feaf5c31": {"signing": "pem-chain", "chain_secret": "KEYSTORE_CHAIN", "java_version": "21", "google_services": "none", "inject_signing_args": True, "build_command": "./gradlew :androidApp:assembleRelease --no-daemon --stacktrace", "artifact_glob": "androidApp/build/outputs/apk/release/*.apk", "mapping_file": "androidApp/build/outputs/mapping/release/mapping.txt", "persist_version": False, "app_name": "Morphont"},
    # HereLiesAz/Middleman (Compose Multiplatform; Android module :androidApp). The app's Gradle build reads
    # the KEYSTORE_FILE / KEYSTORE_PASSWORD / KEY_ALIAS / KEY_PASSWORD environment this workflow provides and the
    # -PversionCode it passes, so signing arguments are not injected on the command line.
    "5a0dcbd891f28129e9994754ae5633768603aeabd45025b4670eb672416e4003": {"signing": "pem-chain", "chain_secret": "KEYSTORE_CHAIN", "java_version": "21", "google_services": "none", "inject_signing_args": False, "build_command": "./gradlew :androidApp:assembleRelease --no-daemon --stacktrace", "artifact_glob": "androidApp/build/outputs/apk/release/*.apk", "mapping_file": "androidApp/build/outputs/mapping/release/mapping.txt", "persist_version": False, "keystore_output": "androidApp/keystore.jks", "app_name": "Middleman"},
    # HereLiesAz/aive (Compose Multiplatform; Android module :androidApp, play flavor). Upload key is
    # KEYSTORE_PRIVATE (or KEYSTORE_RSA) + KEYSTORE_CHAIN as PEM in the aive environment, read by the
    # app's own HAIVE_KEYSTORE_PATH signing config. Rust JNI libraries are built with cargo-ndk;
    # pinned h2g2/Conveyance are included builds. Internal and alpha tracks, every push to main.
    '241b4583d7885007973042f4012d5599162d3846fda0fe5daf018446ab496e76': {'signing': 'pem-chain', 'java_version': '21', 'google_services': 'none', 'package_name': 'com.hereliesaz.aive', 'extra_checkouts': [{'repository': 'HereLiesAz/conveyance-h2g2', 'catalog_version': 'conveyance-h2g2', 'path': 'vendor/conveyance-h2g2'}, {'repository': 'HereLiesAz/Conveyance', 'catalog_version': 'conveyance', 'path': 'vendor/conveyance-h2g2/vendor/Conveyance'}], 'pre_build_command': 'rustup toolchain install stable --profile minimal --target aarch64-linux-android,armv7-linux-androideabi,x86_64-linux-android && rustup default stable && cargo install --locked cargo-ndk; notes=fastlane/metadata/android/en-US/changelogs; mkdir -p "$notes"; last="$(git describe --tags --abbrev=0 HEAD^ 2>/dev/null || true)"; if [ -n "$last" ]; then git log "$last..HEAD" --pretty=format:\'- %s\' --no-merges -n 50 > "$notes/default.txt"; else git log --pretty=format:\'- %s\' --no-merges -20 > "$notes/default.txt"; fi; test -s "$notes/default.txt" || git log -1 --pretty=format:\'- %s\' > "$notes/default.txt"; echo \'=== Release notes ===\'; cat "$notes/default.txt"; for attempt in 1 2 3; do ./gradlew --refresh-dependencies help && break || sleep $((attempt * 20)); done', 'version_arg': 'app.versionCode', 'build_command': 'HAIVE_KEYSTORE_PATH="$KEYSTORE_FILE" HAIVE_KEYSTORE_TYPE=JKS KEY_PASSWORD="$KEYSTORE_PASSWORD" ./gradlew -Papp.versionName="$EFFECTIVE_RELEASE_VERSION_NAME" :androidApp:bundlePlayRelease --stacktrace', 'aab_glob': 'androidApp/build/outputs/bundle/playRelease/*.aab', 'mapping_file': 'androidApp/build/outputs/mapping/playRelease/mapping.txt', 'post_build_command': 'for abi in arm64-v8a armeabi-v7a x86_64; do for lib in androidApp/build/generated/bitcos/jniLibs/$abi/libaive_bitcos.so androidApp/build/generated/djl-tokenizer/jniLibs/$abi/libdjl_tokenizer.so; do test -f "$lib" || { echo "::error::Expected native runtime library was not found: $lib"; exit 1; }; done; done; work="$(mktemp -d)"; unzip -q "$AAB_PATH" \'base/lib/*\' -d "$work"; bad=0; for so in $(find "$work/base/lib/arm64-v8a" "$work/base/lib/x86_64" -name \'*.so\' 2>/dev/null); do align="$(readelf -lW "$so" | awk \'/LOAD/ {print $NF}\' | sort -u | head -1)"; if [ $((align)) -lt 16384 ]; then echo "::error::$(basename "$so") is ${align}-aligned; 16 KB required"; bad=1; fi; done; test "$bad" -eq 0; manifests="$(find androidApp/build/intermediates -type f -path \'*playRelease*\' -name AndroidManifest.xml -print)"; test -n "$manifests" || { echo \'::error::Could not find merged Play manifest for playRelease\'; exit 1; }; if printf \'%s\\n\' "$manifests" | xargs grep -IlE \'InstalledGeminiAccessibilityService|BIND_ACCESSIBILITY_SERVICE\' | grep -q .; then echo \'::error::Play manifest contains the installed-Gemini accessibility bridge\'; exit 1; fi; if printf \'%s\\n\' "$manifests" | xargs grep -IlE \'REQUEST_INSTALL_PACKAGES|androidx\\.core\\.content\\.FileProvider|\\.updates\' | grep -q .; then echo \'::error::Play manifest contains GitHub self-update/sideload components\'; exit 1; fi', 'release_notes_dir': 'fastlane/metadata/android/en-US/changelogs', 'publish_on_push': True, 'publish_default': False, 'tracks': [{'track': 'internal', 'status': 'completed'}, {'track': 'alpha', 'status': 'completed'}], 'release_app_name': 'The Aive'},
    # HereLiesAz/morphont desktop: the canonical four-part version (version_contract), the same one
    # its android-play/github releases take from the same push, grouped under the patch Release
    # next to the Android APK. github_packages exports GH_TOKEN to the build so Gradle
    # can read HereLiesAz/convey from GitHub Packages.
    "00754654f0cb1d3d98f9e7152bcc9575aacbb6d35bbb6e285e7287b0f5ea68dd": {"serialize": True, "version_contract": True, "prepare_command": "test -n \"${VERSION:-}\" || { echo \"::error::canonical version missing\" >&2; exit 1; }\nbase=\"$VERSION_MAJOR.$VERSION_MINOR.$VERSION_PATCH\"\necho \"version=$VERSION\" >> \"$GITHUB_OUTPUT\"\necho \"tag=v$base\" >> \"$GITHUB_OUTPUT\"", "matrix": {"include": [{"os": "ubuntu-latest", "java_version": "21", "gradle": True, "github_packages": True, "artifact_name": "morphont-desktop-linux", "prepare": "sudo apt-get update && sudo apt-get install -y rpm fakeroot", "build": "chmod +x gradlew && ./gradlew packageDeb packageRpm --no-daemon --stacktrace && mkdir -p dist && for f in build/compose/binaries/main/deb/*.deb; do cp \"$f\" \"dist/Morphont-$RELEASE_VERSION-linux-amd64.deb\"; done && for f in build/compose/binaries/main/rpm/*.rpm; do cp \"$f\" \"dist/Morphont-$RELEASE_VERSION-linux-x86_64.rpm\"; done", "artifact_path": "dist/*"}, {"os": "macos-latest", "java_version": "21", "gradle": True, "github_packages": True, "artifact_name": "morphont-desktop-macos-arm64", "build": "chmod +x gradlew && ./gradlew packageDmg --no-daemon --stacktrace && mkdir -p dist && for f in build/compose/binaries/main/dmg/*.dmg; do cp \"$f\" \"dist/Morphont-$RELEASE_VERSION-macos-arm64.dmg\"; done", "artifact_path": "dist/*"}, {"os": "macos-15-intel", "java_version": "21", "gradle": True, "github_packages": True, "artifact_name": "morphont-desktop-macos-x86_64", "build": "chmod +x gradlew && ./gradlew packageDmg --no-daemon --stacktrace && mkdir -p dist && for f in build/compose/binaries/main/dmg/*.dmg; do cp \"$f\" \"dist/Morphont-$RELEASE_VERSION-macos-x86_64.dmg\"; done", "artifact_path": "dist/*"}, {"os": "windows-latest", "java_version": "21", "gradle": True, "github_packages": True, "shell": "pwsh", "artifact_name": "morphont-desktop-windows", "build": "./gradlew.bat packageMsi --no-daemon --stacktrace; if ($LASTEXITCODE) { exit $LASTEXITCODE }; New-Item -ItemType Directory -Force dist | Out-Null; Get-ChildItem build/compose/binaries/main/msi/*.msi | ForEach-Object { Copy-Item $_.FullName \"dist/Morphont-$env:RELEASE_VERSION-windows-x64.msi\" }", "artifact_path": "dist/*"}]}, "allow_partial": True, "release_when": "always", "tag_mode": "prepare-output", "force_tag": False, "prerelease": False, "release_name_prefix": "Morphont", "title_template": "Morphont $VERSION", "body_template": "Morphont desktop installers built from commit $BUILD_SHA: Windows (.msi), macOS (.dmg for Apple silicon and Intel), Linux (.deb, .rpm). The builds are unsigned: on macOS right-click the app and choose Open the first time; on Windows choose More info then Run anyway if SmartScreen asks."},
    # HereLiesAz/Middleman desktop: Compose Desktop packages from :composeApp, tagged desktop-v<major.minor.patch> so
    # they never share a tag with the Android release (bare major.minor.patch) or the old v0.1.0 pre-release.
    "3a5b92d9fba6c2af0272f1dd00a7a6ff6c96e8899accbd880a3c15d0d4e24ec6": {"serialize": True, "version_contract": True, "prepare_command": "test -n \"${VERSION:-}\" || { echo \"::error::canonical version missing\" >&2; exit 1; }\nbase=\"$VERSION_MAJOR.$VERSION_MINOR.$VERSION_PATCH\"\necho \"version=$VERSION\" >> \"$GITHUB_OUTPUT\"\necho \"tag=desktop-v$base\" >> \"$GITHUB_OUTPUT\"", "matrix": {"include": [{"os": "ubuntu-latest", "java_version": "21", "gradle": True, "artifact_name": "middleman-desktop-linux", "prepare": "sudo apt-get update && sudo apt-get install -y rpm fakeroot", "build": "chmod +x gradlew && ./gradlew :composeApp:packageDeb :composeApp:packageRpm --no-daemon --stacktrace && mkdir -p dist && for f in composeApp/build/compose/binaries/main/deb/*.deb; do cp \"$f\" \"dist/Middleman-$RELEASE_VERSION-linux-amd64.deb\"; done && for f in composeApp/build/compose/binaries/main/rpm/*.rpm; do cp \"$f\" \"dist/Middleman-$RELEASE_VERSION-linux-x86_64.rpm\"; done", "artifact_path": "dist/*"}, {"os": "macos-latest", "java_version": "21", "gradle": True, "artifact_name": "middleman-desktop-macos-arm64", "build": "chmod +x gradlew && ./gradlew :composeApp:packageDmg --no-daemon --stacktrace && mkdir -p dist && for f in composeApp/build/compose/binaries/main/dmg/*.dmg; do cp \"$f\" \"dist/Middleman-$RELEASE_VERSION-macos-arm64.dmg\"; done", "artifact_path": "dist/*"}, {"os": "macos-15-intel", "java_version": "21", "gradle": True, "artifact_name": "middleman-desktop-macos-x86_64", "build": "chmod +x gradlew && ./gradlew :composeApp:packageDmg --no-daemon --stacktrace && mkdir -p dist && for f in composeApp/build/compose/binaries/main/dmg/*.dmg; do cp \"$f\" \"dist/Middleman-$RELEASE_VERSION-macos-x86_64.dmg\"; done", "artifact_path": "dist/*"}, {"os": "windows-latest", "java_version": "21", "gradle": True, "shell": "pwsh", "artifact_name": "middleman-desktop-windows", "build": "./gradlew.bat :composeApp:packageMsi --no-daemon --stacktrace; if ($LASTEXITCODE) { exit $LASTEXITCODE }; New-Item -ItemType Directory -Force dist | Out-Null; Get-ChildItem composeApp/build/compose/binaries/main/msi/*.msi | ForEach-Object { Copy-Item $_.FullName \"dist/Middleman-$env:RELEASE_VERSION-windows-x64.msi\" }", "artifact_path": "dist/*"}]}, "allow_partial": True, "release_when": "always", "tag_mode": "prepare-output", "force_tag": False, "prerelease": False, "release_name_prefix": "Middleman", "title_template": "Middleman $VERSION", "body_template": "Middleman desktop installers built from commit $BUILD_SHA: Windows (.msi), macOS (.dmg for Apple silicon and Intel), Linux (.deb, .rpm). The builds are unsigned: on macOS right-click the app and choose Open the first time; on Windows choose More info then Run anyway if SmartScreen asks."},
    # HereLiesAz/stencil-artist desktop: Compose Desktop packages from :desktopApp, tagged desktop-v<major.minor.patch> so
    # they never share a tag with the Android release (the bare version).
    "61865bceebcc36e8848a886b0b96ec068066d6627b31010288fc138c60cc1c9b": {"serialize": True, "version_contract": True, "prepare_command": "test -n \"${VERSION:-}\" || { echo \"::error::canonical version missing\" >&2; exit 1; }\nbase=\"$VERSION_MAJOR.$VERSION_MINOR.$VERSION_PATCH\"\necho \"version=$VERSION\" >> \"$GITHUB_OUTPUT\"\necho \"tag=desktop-v$base\" >> \"$GITHUB_OUTPUT\"", "matrix": {"include": [{"os": "ubuntu-latest", "java_version": "17", "gradle": True, "artifact_name": "stencil-artist-desktop-linux", "prepare": "sudo apt-get update && sudo apt-get install -y fakeroot", "build": "chmod +x gradlew && ./gradlew :desktopApp:packageDeb --no-daemon --stacktrace && mkdir -p dist && for f in desktopApp/build/compose/binaries/main/deb/*.deb; do cp \"$f\" \"dist/StencilArtist-$RELEASE_VERSION-linux-amd64.deb\"; done", "artifact_path": "dist/*"}, {"os": "macos-latest", "java_version": "17", "gradle": True, "artifact_name": "stencil-artist-desktop-macos-arm64", "build": "chmod +x gradlew && ./gradlew :desktopApp:packageDmg --no-daemon --stacktrace && mkdir -p dist && for f in desktopApp/build/compose/binaries/main/dmg/*.dmg; do cp \"$f\" \"dist/StencilArtist-$RELEASE_VERSION-macos-arm64.dmg\"; done", "artifact_path": "dist/*"}, {"os": "macos-15-intel", "java_version": "17", "gradle": True, "artifact_name": "stencil-artist-desktop-macos-x86_64", "build": "chmod +x gradlew && ./gradlew :desktopApp:packageDmg --no-daemon --stacktrace && mkdir -p dist && for f in desktopApp/build/compose/binaries/main/dmg/*.dmg; do cp \"$f\" \"dist/StencilArtist-$RELEASE_VERSION-macos-x86_64.dmg\"; done", "artifact_path": "dist/*"}, {"os": "windows-latest", "java_version": "17", "gradle": True, "shell": "pwsh", "artifact_name": "stencil-artist-desktop-windows", "build": "./gradlew.bat :desktopApp:packageMsi --no-daemon --stacktrace; if ($LASTEXITCODE) { exit $LASTEXITCODE }; New-Item -ItemType Directory -Force dist | Out-Null; Get-ChildItem desktopApp/build/compose/binaries/main/msi/*.msi | ForEach-Object { Copy-Item $_.FullName \"dist/StencilArtist-$env:RELEASE_VERSION-windows-x64.msi\" }", "artifact_path": "dist/*"}]}, "allow_partial": True, "release_when": "always", "tag_mode": "prepare-output", "force_tag": False, "prerelease": False, "release_name_prefix": "Stencil Artist", "title_template": "Stencil Artist desktop $VERSION", "body_template": "Stencil Artist desktop installers built from commit $BUILD_SHA: Windows (.msi), macOS (.dmg for Apple silicon and Intel), Linux (.deb). The builds are unsigned: on macOS right-click the app and choose Open the first time; on Windows choose More info then Run anyway if SmartScreen asks."},
    "e27bd12865d67d2b1c70163a463a38a043c90869fd8d319a4097d7b2412852ed": {"signing": "raw-jks", "build_command": "./gradlew bundlePlaystoreRelease", "aab_glob": "app/build/outputs/bundle/playstoreRelease/*.aab", "arcore_local_properties": True, "persist_version": True},
    "bc33a453efa94395260c9b521a0fc01da92a27a8da0181d2c598770148ee6007": {"signing": "raw-jks", "build_command": "./gradlew bundleRelease", "aab_glob": "app/build/outputs/bundle/release/*.aab", "persist_version": True},
    # GraffitiXR: preinstall its pinned NDK (core/nativebridge) with sdkmanager before Gradle. AGP's own
    # mid-configuration NDK download arrived corrupt on the runner ("Archive is not a ZIP archive").
    "f637fcde293eeaaa50671b2f6313751cd044a6419c37ebba3678dd702940d94a": {"signing": "raw-jks", "setup_android": True, "android_packages": "platform-tools ndk;28.2.13676358", "build_command": "./gradlew bundleRelease", "aab_glob": "app/build/outputs/bundle/release/*.aab", "arcore_local_properties": True, "persist_version": True},
    "c99c3eed02d6deb557eaba891c904d3fcdabde1c27a518dee8c7e8e422b92b98": {"arcore_manifest_api_key": True, "signing": "pem-chain", "build_command": "./gradlew bundleRelease", "aab_glob": "app/build/outputs/bundle/release/*.aab", "version_mode": "git-count", "version_arg": "versionBuild", "inject_signing_args": True, "persist_version": False, "tracks": [{"track": "internal", "status": "completed"}, {"track": "alpha", "status": "completed"}, {"track": "beta", "status": "draft"}, {"track": "production", "status": "draft"}]},
    "dee6f7b8f329c64093b03787ecab565a92a6eab18a8a14c5d5d49d6815e045d0": {"signing": "pem-chain", "java_version": "17", "build_command": "./gradlew bundlePlayRelease --build-cache", "aab_glob": "app/build/outputs/bundle/playRelease/*.aab", "inject_signing_args": True, "google_services": "raw", "tracks_from_inputs": True, "publish_default": False},
    # AZP Package Release — HereLiesAz/aive. No model asset or upstream URL:
    # `npm run build` writes every package to build/azp/ and all of them ship.
    "daa7c2c9b42632686d27a6ac2571e5ca36223fceb5a2a8e23d58f3fc2cb76a57": {"packages_glob": "build/azp/*.azp"},
    "d97ccb161c6ef03fda005a7053d4de85c1cd9cf97785ccf7a8e777ca5ef31ee5": {"asset": "style.onnx", "model_url": "https://huggingface.co/onnx-community/fast-neural-style-mosaic/resolve/main/mosaic.onnx"},
    "c43f374050664d850b17bfd5ceb78a1911b3cdf1e306448609944c02949e32aa": {"asset": "gtcrn_simple.onnx", "model_url": "https://huggingface.co/onnx-community/gtcrn/resolve/main/gtcrn_simple.onnx"},
    "d8c762275c29a2b6fd557eca12c44756ec7235d4c7fb03a9a447eecc5838eaa0": {"asset": "lama.onnx", "model_url": "https://huggingface.co/Carve/LaMa-ONNX/resolve/main/lama_fp32.onnx"},
    "568a9897992715e3f68494df838280782f3802894d1443e8116515f59e7d9335": {"asset": "midas.onnx", "model_url": "https://huggingface.co/julienkay/sentis-MiDaS/resolve/main/midas_v21_small_256.onnx"},
    "2035037f33e3e03869b40dee3f370dc5ddc7624d7739a14387e75279d789464a": {"asset": "mirnet.onnx", "model_url": "https://huggingface.co/onnx-community/mirnet/resolve/main/mirnet.onnx"},
    "68ae6a768bec59f03798cbe48aabe8f40fa6a766ac1b7f4de4d3fe263e6b239c": {"asset": "face-embed.onnx", "model_url": "https://huggingface.co/onnx-community/mobilefacenet/resolve/main/mobilefacenet.onnx"},
    "a9972b81ec5bacc17dd1c0e940d33db72f01ffed2731912009de3c1162ef8225": {"asset": "mobilenetv3.onnx", "model_url": "https://huggingface.co/onnx-community/mobilenetv3_small_100/resolve/main/onnx/model.onnx"},
    "6a8a4056fd16575bc5467fe85cd817c210246759bb14c77410a6d24843cd056f": {"asset": "moondream2.onnx", "model_url": "https://huggingface.co/onnx-community/moondream2/resolve/main/onnx/model.onnx"},
    "dcb6b7518a06d3dc61e567155044371fd6bd8b31027e0b70fed1aff8c18afd4e": {"asset": "tts.onnx", "model_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx"},
    "3410ad7b1417abab4d9a83d2722e498b82804b1ac21e87bb2329ec645b0760b2": {"asset": "segmentation.onnx", "model_url": "https://huggingface.co/onnx-community/pyannote-segmentation-3.0/resolve/main/segmentation.onnx"},
    "ef7cbad07655eecfac60a227b0b2aaafc5176d188cd3f196e298aaa644d4022f": {"asset": "realesrgan.onnx", "model_url": "https://huggingface.co/Xenova/real-esrgan-x4/resolve/main/onnx/model.onnx"},
    "6c427bb8947e75e2b24dffba12970f6b06109612995bfc29765745efe5e678b6": {"asset": "version-RFB-320.onnx", "model_url": "https://huggingface.co/onnx-community/ultraface-version-RFB-320/resolve/main/version-RFB-320.onnx"},
    "df219e18f056f70c71d3f68c3a73a8ce5d8b3834525f018f7e663f1f7073ab8f": {"asset": "embedding.onnx", "model_url": "https://huggingface.co/onnx-community/wespeaker-voxceleb-resnet34-LM/resolve/main/embedding.onnx"},
    "14fb07a3c131ebc9bc352b5fe31e82b9d451fac8625b7c355261e7f066e481a2": {"asset": "whisper-base.onnx", "model_url": "https://huggingface.co/onnx-community/whisper-base/resolve/main/onnx/model.onnx"},
    "c53b3701ed073a143ff089ff92b0b3ecf4e6316ea04631734b18898fb0613255": {"asset": "yamnet.onnx", "model_url": "https://huggingface.co/onnx-community/yamnet/resolve/main/yamnet.onnx"},
    "4574d6f09eca2407de0f4303494e984c4bba5b3edcc035a5903824ce0ef58315": {"signing": "raw-jks", "java_version": "17", "inject_signing_args": True, "google_services": "none", "test_command": "./gradlew testDebugUnitTest --build-cache --no-daemon --stacktrace", "build_command": "./gradlew assembleRelease -PreleaseVersionName=1.0.0.$RUN_NUMBER -PreleaseVersionCode=$RUN_NUMBER --build-cache --no-daemon --stacktrace", "artifact_glob": "app/build/outputs/apk/release/*.apk", "persist_version": False, "version_mode": "run-number-base", "base_version": "1.0.0", "asset_name_mode": "app-v-version", "move_tag": False, "prerelease": False, "wrapper_validation": False, "keystore_output": "app/keystore.jks", "app_name": "HereLiesAz-Admin"},
    "09588a228454cd17abb67313111597bf62edf69ac9286a225bed91913b7ffb35": {"signing": "pem-chain", "chain_secret": "CHAIN", "java_version": "17", "inject_signing_args": True, "test_command": "./gradlew testDebugUnitTest", "app_name": "MadeMeDance"},
    "aeb8bc10311d29a49ceb316a824021c2ef6f17847d459bea89ace81f5f96c1df": {"signing": "pem-chain", "chain_secret": "KEYSTORE_CHAIN", "java_version": "17", "inject_signing_args": True, "arcore_local_properties": True},
    "66b945d96e416473a7bf667158784b6b6175b8afbcc922bc073d17a22387fa24": {"signing": "raw-jks", "java_version": "21", "arcore_local_properties": True, "app_name": "GraffitiXR"},
    "ba191c6a57ff4008bd50e08df3f5b931095de753fddb7a669f3d66445c2032a0": {"lib_dir": "app/libs", "opencv": True, "opencv_layout": "sdk-root", "glm_layout": "archive-root"},
    "8e5f1bac9cf34a4b89d0d49d1a137c46a18212420d820f3103e5020b6628a0ff": {"lib_dir": "libs", "opencv": True, "opencv_layout": "sdk-contents", "glm_layout": "headers"},
    "320489791ba36be59acabf9ac3b0267bfaab93e7e68e4b40700a5016a90bc1ef": {"lib_dir": "libs", "opencv": True, "opencv_layout": "sdk-contents", "glm_layout": "headers"},
    "e16a42da22d3d1d1fcc2027f8904587003b09a058f1ace5135d131a4eac2b288": {"languages": ["actions", "javascript-typescript"]},
    "7e105503a4469dc6efca0ac829f5bb9a6ab2ea6a9e18d674b842fc83340510b6": {"java_version": "19", "build_command": "./gradlew clean assembleDebug --no-build-cache"},
    "1c85cedbe13e2334c6ec9d887ee06ee6fc81827311b8ed50278de225b90f17ba": {"java_version": "19", "build_command": "./gradlew clean assembleGithubDebug --no-build-cache"},
    "888afc38304e373a2efcb201edf4be0eb263cb606ec4498f377e7972ba976fac": {"languages": ["java-kotlin"], "build_mode": "autobuild"},
    "5fe909668facbf1604c5b7b3b84ba42ecff633f5ed2a52a4ba54180d8a0053d0": {
        "kind": "python",
        "os": ["ubuntu-latest"],
        "python_versions": ["3.10", "3.11", "3.12"],
        "install_command": "python -m pip install --upgrade pip\npip install -r requirements.txt\npip install -e \".[dev]\"",
        "command": "pytest -q",
    },
    "a14103076f04d0dcf7520701410782ec0ef741cd41fcbb42c54b8b7c169be69a": {
        "kind": "python",
        "os": ["ubuntu-latest"],
        "python_versions": ["3.12"],
        "install_command": "python -m pip install --upgrade pip\npip install -e \".[train,test]\"",
        "command": "pytest -q\nonwordly-arithmetic",
        "report_path": "results/001-arithmetic-curriculum/**",
        "report_when": "always",
        "retention_days": 30,
        "timeout_minutes": 360,
    },
    "89de5ece52df893092d584de3375396b32bc294f5212bc274130a540424a93fc": {
        "kind": "kaggle",
        "title": "Onwordly Experiment 001",
        "kernel_slug": "onwordly-experiment",
        "unique_kernel_per_run": True,
        "accelerator": "NvidiaTeslaT4",
        "setup_command": "python -m pip install --upgrade pip\npip install -e \".[train,test]\"",
        "command": "pytest -q\nonwordly-kaggle",
        "async_callback": True,
        "callback_ttl_seconds": 28800,
        "kaggle_timeout_seconds": 21600,
        "retention_days": 30,
        "timeout_minutes": 20,
    },
    "8d6665414985e370ab0f1227d15102696a92757585ddbb4266b5a4fe1f5c105b": {
        "kind": "kaggle",
        "title": "Aive Orchestration Specialists v3",
        "kernel_slug": "aive-orchestration-specialists-v3",
        "unique_kernel_per_run": True,
        "accelerator": "NvidiaTeslaT4",
        "setup_command": "python -m pip install --upgrade pip\npython -m pip install jupyter nbconvert",
        "command": "jupyter nbconvert --to notebook --execute tools/orchestration_training/aive_orchestration_specialists.ipynb --output orchestration-v3-run.ipynb --output-dir /kaggle/working --ExecutePreprocessor.timeout=-1",
        "async_callback": True,
        "callback_ttl_seconds": 28800,
        "kaggle_timeout_seconds": 21600,
        "retention_days": 30,
        "timeout_minutes": 20,
        "release_tag": "orchestration-utilities-v3",
        "release_title": "orchestration-utilities-v3",
        "release_notes": "Gated Aive orchestration specialists: multitask and per-role adapter release shapes.",
        "release_prerelease": True,
        "release_publish_on_push": True,
        "release_assets_glob": "kaggle-output/orchestration-v3-output/assets/*",
    },
    "1e1a288d8b11d79b01237145826c5d0dd03a1398dc40685fefbe5ab1e9ec66e7": {
        "kind": "python",
        "os": ["ubuntu-latest"],
        "python_versions": ["3.9", "3.10", "3.11"],
        "install_command": "python -m pip install --upgrade pip\npython -m pip install flake8 pytest\nif [ -f requirements.txt ]; then pip install -r requirements.txt; fi\nif [ -f linux_app/requirements.txt ]; then pip install -r linux_app/requirements.txt; fi\nif [ -f pwnagotchi_raspi/requirements.txt ]; then pip install -r pwnagotchi_raspi/requirements.txt; fi",
        "command": "flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics\nflake8 . --count --exit-zero --max-complexity=10 --max-line-length=127 --statistics\npytest",
    },
    "76ed7e227ffb3569d5c7ff6dc196e029a9be297c6e18413c0dce509f48d0a1ac": {
        "kind": "python",
        "os": ["ubuntu-latest", "macos-latest"],
        "python_versions": ["3.10.0", "3.11.0"],
        "install_command": "pip install --upgrade pip\npip install wheel\npip install -r requirements/dev.txt",
        "command": "flake8 . --count --show-source --statistics\nflake8 . --count --exit-zero --max-line-length=127 --statistics\npytest\nmypy --pretty theHarvester/*/*.py\nmypy --pretty theHarvester/*/*/*.py\npython theHarvester.py -d apple.com -b anubis\npython theHarvester.py -d yale.edu -b baidu\npython theHarvester.py -d yale.edu -b bing\npython theHarvester.py -d yale.edu -b certspotter\npython theHarvester.py -d hcl.com -b crtsh\npython theHarvester.py -d yale.edu -b dnsdumpster\npython theHarvester.py -d yale.edu -b duckduckgo\npython theHarvester.py -d yale.edu -b hackertarget\npython theHarvester.py -d yale.edu -b intelx\npython theHarvester.py -d yale.edu -b otx\npython theHarvester.py -d yale.edu -b qwant\npython theHarvester.py -d yale.edu -b rapiddns\npython theHarvester.py -d yale.edu -b sublist3r\npython theHarvester.py -d yale.edu -b threatcrowd\npython theHarvester.py -d yale.edu -b threatminer\npython theHarvester.py -d yale.edu -b urlscan\npython theHarvester.py -d yale.edu -b yahoo\npython theHarvester.py -d yale.edu -c",
    },
    "10548e68e51337b353f1bb359e619b9e4e541e09028b3d67bec2ab33f3f65065": {
        "kind": "node",
        "package_manager": "npm",
        "node_version": "22",
        "command": "npm ci\nnpm run typecheck\nnpm test\nnpm run build",
    },
    "b39fb843f7d476e46f871a0d9893e572be0c10158021ef707640b7d3f2baa721": {
        "kind": "node",
        "package_manager": "pnpm",
        "package_manager_version": "10.33.0",
        "node_version": "22",
        "database_url": "postgresql://pricepilot:pricepilot@localhost:5432/pricepilot?schema=public",
        "command": "pnpm install --frozen-lockfile\npnpm --filter @sail/db db:deploy\npnpm lint\npnpm typecheck\npnpm test\npnpm build\npnpm --filter @sail/web exec playwright install --with-deps chromium\npnpm --filter @sail/web e2e",
        "report_path": "apps/web/playwright-report/",
        "report_when": "failure",
        "retention_days": 7,
    },
    "0b7b065e8862e6c031ece662ec8e4a6b3f38ce4e1eb665d2abb38dc0bd3453ff": {
        "kind": "node",
        "package_manager": "npm",
        "node_version": "22",
        "java_version": "17",
        "command": "npm install -g firebase-tools@13\nnpm ci\nfirebase setup:emulators:firestore\nfirebase emulators:start --only firestore,storage --project barbacker-rules-test > emulator.log 2>&1 &\nemulator_pid=$!\ncleanup() { kill \"$emulator_pid\" 2>/dev/null || true; echo '--- emulator.log tail ---'; tail -200 emulator.log || true; }\ntrap cleanup EXIT\nready=false\nfor i in $(seq 1 60); do\n  if (echo > /dev/tcp/127.0.0.1/8080) 2>/dev/null && (echo > /dev/tcp/127.0.0.1/9199) 2>/dev/null; then ready=true; break; fi\n  sleep 1\ndone\nif [ \"$ready\" != true ]; then echo 'emulators did not come up'; tail -200 emulator.log; exit 1; fi\nnpx vitest --run --config vitest.rules.config.ts\n( cd functions && npm ci && npm run build && npm test )",
    },
    "52ca995d48319a2c683fa64cd248e8cdab22514d19dd7df731d47adc7db6e3cd": {"kind": "gradle", "java_version": "17", "validate_wrapper": False, "command": "./gradlew testDebugUnitTest --build-cache --no-daemon --stacktrace\n./gradlew assembleDebug --build-cache --no-daemon --stacktrace", "report_path": "app/build/reports/tests/\napp/build/outputs/apk/debug/*.apk", "report_when": "always", "retention_days": 7},
    "41fe12a37af090d9bbb2d801dc044c858f4620f9215678277c71d9a83a5fd22d": {
        "kind": "gradle",
        "java_version": "21",
        "validate_wrapper": True,
        "command": "./gradlew build",
    },
    "e0453104ae87efbcbaff88ffbf48bb4f13960d6793b9b0961e26930e9738b5c3": {
        "kind": "gradle",
        "java_version": "21",
        "command": "./gradlew :composeApp:detekt :shared:detektMetadataMain :shared:detektAndroidMain -PskipAutoIncrementVersion",
    },
    "efd2a9e25587d0b98bfac920bbece460f9391789dddc7b2f49d20a318b2a1826": {
        "kind": "gradle",
        "java_version": "21",
        "validate_wrapper": True,
        "command": "./gradlew -Pcuedetat.coreOnly=true allTests --stacktrace",
        "report_path": "core/*/build/reports/tests/\ncore/*/build/test-results/",
        "report_when": "always",
        "retention_days": 14,
    },
    "802e95696b2de19f1ee773ff2bbd52f361bcddf92eb5320c2279abda51c0de46": {
        "kind": "gradle",
        "java_version": "21",
        "validate_wrapper": True,
        "setup_android": True,
        "android_packages": "platforms;android-37.0 platforms;android-37.1 build-tools;37.0.0",
        "command": "./gradlew build --stacktrace",
        "report_path": "**/build/reports/tests/",
        "report_when": "failure",
        "retention_days": 7,
    },
    "9f8a0b11a0bcc7c92f361efebd7d443dfdcb9e92516378b9d689eee0a10222bd": {
        "kind": "gradle",
        "java_version": "21",
        "extra_checkout_repository": "HereLiesAz/Conveyance",
        "extra_checkout_ref": "b3e13674df9dfbcc0b35f800b57d78a305d07b03",
        "extra_checkout_path": "vendor/Conveyance",
        "command": "./gradlew desktopTest compileKotlinDesktop compileKotlinJs compileKotlinWasmJs compileAndroidMain",
    },
    "ecd3d0b9d749eee197622cfcd6eec22c54bf46270553ec35253297ed9d4d8674": {
        "kind": "gradle",
        "java_version": "17",
        "working_directory": "cmp",
        "command": "./gradlew :shared:desktopTest --stacktrace\n./gradlew :composeApp:assembleDebug --stacktrace\n./gradlew :composeApp:desktopJar --stacktrace",
        "report_path": "cmp/shared/build/reports/tests/",
        "report_when": "failure",
        "retention_days": 7,
    },
    "ca84d43ee0762c0d02fb98325047a1b5aee2be2c832c16972af7775c265e465a": {
        "kind": "gradle",
        "java_version": "21",
        "setup_android": True,
        "android_packages": "platform-tools",
        "command": "./gradlew testDebugUnitTest\n./gradlew :shared:desktopTest :desktopApp:test",
        "report_path": "app/build/reports/tests/testDebugUnitTest\nshared/build/reports/tests/desktopTest\ndesktopApp/build/reports/tests/test",
        "report_when": "always",
        "retention_days": 14,
    },
    "9f8da3bca25bfd3dc0b79ccbf911454b10d940e597e3bfeed73995cdc8bd8551": {
        "kind": "gradle",
        "java_version": "21",
        "pre_command": "sed -e 's/{{PROJECT_NUMBER}}/000000000000/' -e 's/{{PROJECT_ID}}/lexorcist-ci/' -e 's/{{APP_ID}}/1:000000000000:android:0000000000000000000000/' -e 's/{{CLIENT_ID}}/000000000000-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.apps.googleusercontent.com/' -e 's/{{GOOGLE_SERVICES_API_KEY}}/AIzaSyAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA/' app/google-services.template.json > app/google-services.json",
        "command": "./gradlew projects --no-daemon\n./gradlew :shared:assemble :app:compileDebugKotlin --no-daemon\n./gradlew :shared:allTests :app:testDebugUnitTest --no-daemon\n./gradlew :app:assembleDebug --no-daemon\n./gradlew :app:minifyReleaseWithR8 --no-daemon",
        "report_path": "app/build/reports/tests/\napp/build/test-results/\nshared/build/reports/tests/\nshared/build/test-results/",
        "report_when": "always",
        "retention_days": 7,
    },
    "3b152efa3c299bbb83309c04d844b1292a3346a844ba1d3193a6beaa7a5c0699": {
        "kind": "gradle",
        "java_version": "21",
        "command": "./gradlew wasmJsBrowserDistribution --no-daemon",
    },
    "f8094e4c2c08c047dc17b2ccb7766dab14eeb775d66238b2c1f93c06fe995cce": {
        "kind": "docker",
        "command": "docker build . --file Dockerfile --tag theharvester:ci",
    },
    "8d0bee7aa3ab78d04396737b8f3fdde27eb3f4164f501979a811cac647b569b7": {
        "kind": "gradle",
        "java_version": "21",
        "inject_google_services": True,
        "command": "node webruntime/src/test/js/jsx-source-chain.test.mjs\nnode webruntime/src/test/js/loader-import-cycle.test.mjs\nnode webruntime/src/test/js/jsx-array-children.test.mjs\nnode webruntime/src/test/js/bridge-source-priority.test.mjs\nset +e\n( timeout --kill-after=1m 25m bash -eo pipefail -c './gradlew assembleDebug bundlePlay testDebugUnitTest desktopMainClasses lintDebug --continue' 2>&1 | tee build.log; echo \"${PIPESTATUS[0]}\" > /tmp/build_exit_code ) &\nBUILD_PID=$!\n( sleep 600; if kill -0 \"$BUILD_PID\" 2>/dev/null; then JCMD=\"${JAVA_HOME:+$JAVA_HOME/bin/jcmd}\"; JCMD=\"${JCMD:-jcmd}\"; for pid in $(\"$JCMD\" -l 2>/dev/null | awk '{print $1}'); do \"$JCMD\" \"$pid\" Thread.print 2>&1 || true; done; fi ) &\nWATCHDOG_PID=$!\nwait \"$BUILD_PID\"\npkill -P \"$WATCHDOG_PID\" 2>/dev/null || true\nkill \"$WATCHDOG_PID\" 2>/dev/null || true\nwait \"$WATCHDOG_PID\" 2>/dev/null || true\nEXIT_CODE=$(cat /tmp/build_exit_code 2>/dev/null || echo 1)\nexit \"$EXIT_CODE\"",
    },
    "6ab641050248a526163bd43e627e6bf32c80a618fa1b0bfb4dbf3d24e1e8c697": {
        "kind": "gradle",
        "java_version": "21",
        "setup_android": True,
        "android_packages": "platform-tools",
        "timeout_minutes": 45,
        "cache_path": "stremio-aars",
        "cache_key": "stremio-media-Linux-c1306a42981a2d8eb7c758c3d4e3001c365bc0fd-v4",
        "extra_checkout_repository": "Stremio/media",
        "extra_checkout_ref": "c1306a42981a2d8eb7c758c3d4e3001c365bc0fd",
        "extra_checkout_path": "vendor/stremio-media",
        "command": "set -euo pipefail\nmissing=0\nfor aar in lib-exoplayer-release.aar lib-decoder-av1-release.aar lib-decoder-ffmpeg-release.aar lib-decoder-iamf-release.aar lib-decoder-mpegh-release.aar; do test -s \"stremio-aars/$aar\" || missing=1; done\nif [ \"$missing\" -ne 0 ]; then chmod +x ci/build-stremio-media.sh; ./ci/build-stremio-media.sh vendor/stremio-media stremio-aars; fi\nfor aar in lib-exoplayer-release.aar lib-decoder-av1-release.aar lib-decoder-ffmpeg-release.aar lib-decoder-iamf-release.aar lib-decoder-mpegh-release.aar; do test -s \"stremio-aars/$aar\" || { echo \"Missing Stremio playback artifact: $aar\" >&2; exit 1; }; cp \"stremio-aars/$aar\" \"playbackcore/libs/$aar\"; done\nchmod +x gradlew\n./gradlew :app:testDebugUnitTest :app:lintDebug :app:assembleDebug --no-daemon --stacktrace",
    },
    # Android apps moved off the deleted android-release (2026-10-06).
    "0133e412c2a64c4edc936746849a00081d7bb7992d2fc2f257ac18f0fca67622": {"signing": "pem-chain", "chain_secret": "KEYSTORE_CHAIN", "java_version": "21", "inject_signing_args": True, "google_services": "raw", "build_command": "./gradlew assembleGithubRelease --no-daemon --stacktrace", "artifact_glob": "app/build/outputs/apk/github/release/*.apk", "mapping_file": "app/build/outputs/mapping/githubRelease/mapping.txt", "persist_version": False, "app_name": "Guillotine"},
    "2a900a0c5f9e6a75390b11a60093529d4f775c379a04a96f307c909e57e1f95b": {"signing": "pem-chain", "java_version": "21", "google_services": "none", "inject_signing_args": True, "package_name": "com.hereliesaz.mademedance", "build_command": "./gradlew :app:bundleRelease --no-daemon --stacktrace", "aab_glob": "app/build/outputs/bundle/release/*.aab", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "publish_on_push": True, "publish_default": True, "tracks": PLAY_TRACKS, "release_app_name": "MadeMeDance"},
    "3b7526934ce3ce3fb78aaee9c51fbf1f352bbe5ca2d1b55de2c7f117d79c2bca": {"signing": "pem-chain", "chain_secret": "KEYSTORE_CHAIN", "java_version": "21", "google_services": "none", "inject_signing_args": True, "build_command": "./gradlew :app:assembleRelease --no-daemon --stacktrace", "artifact_glob": "app/build/outputs/apk/release/*.apk", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "persist_version": False, "app_name": "MadeMeDance"},
    "cfe3be78c9ec54d03bd41fc0798ba444749746cb398380dd4e160d40e7c3d88b": {"arcore_manifest_api_key": True, "signing": "pem-chain", "chain_secret": "KEYSTORE_CHAIN", "java_version": "21", "google_services": "none", "inject_signing_args": True, "version_mode": "git-count", "build_command": "./gradlew :app:assembleRelease -PversionBuild=$VERSION_BUILD -PversionName=$VERSION --stacktrace", "artifact_glob": "app/build/outputs/apk/release/*.apk", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "persist_version": False, "app_name": "CueDetat"},
    "617566c4513d3e88abea339ba9723714bccf7390b9e5d7a1354933621e7555bd": {"signing": "pem-chain", "java_version": "21", "google_services": "raw", "inject_signing_args": True, "package_name": "com.hereliesaz.qard", "build_command": "./gradlew :app:bundlePlayRelease --no-daemon --stacktrace", "aab_glob": "app/build/outputs/bundle/playRelease/*.aab", "mapping_file": "app/build/outputs/mapping/playRelease/mapping.txt", "publish_on_push": True, "publish_default": True, "tracks": PLAY_TRACKS, "release_app_name": "QaRd"},
    "1b216cda59456992848c94116ff84b1760cd611f23b95abec42abd128021936d": {"signing": "pem-chain", "chain_secret": "KEYSTORE_CHAIN", "java_version": "21", "google_services": "none", "inject_signing_args": True, "build_command": "./gradlew :app:assembleFossRelease --no-daemon --stacktrace", "artifact_glob": "app/build/outputs/apk/foss/release/*.apk", "mapping_file": "app/build/outputs/mapping/fossRelease/mapping.txt", "persist_version": False, "app_name": "QaRd"},
    "53349028cffc368ccfbe136de8b8172f2e630bef5f3af7b03bb82d928e79060c": {"signing": "pem-chain", "java_version": "21", "google_services": "raw", "require_google_services": True, "inject_signing_args": True, "package_name": "com.hereliesaz.lexorcist", "build_command": "./gradlew :app:bundleRelease --no-daemon --stacktrace", "aab_glob": "app/build/outputs/bundle/release/*.aab", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "publish_on_push": True, "publish_default": True, "tracks": PLAY_TRACKS, "release_app_name": "The Lexorcist"},
    "9499cb9e58121ffdd6224419428fbbe547aea333580b565b3992d3459af0f53d": {"signing": "pem-chain", "chain_secret": "KEYSTORE_CHAIN", "java_version": "21", "google_services": "raw", "require_google_services": True, "package_name": "com.hereliesaz.lexorcist", "inject_signing_args": True, "build_command": "./gradlew :app:assembleRelease --no-daemon --stacktrace", "artifact_glob": "app/build/outputs/apk/release/*.apk", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "persist_version": False, "app_name": "The Lexorcist"},
    "c7e122f70a64cbbe2e7ea3f19b61c68313686693ada5e2b804f766f2fc7bb361": {"signing": "pem-chain", "java_version": "21", "google_services": "none", "inject_signing_args": False, "version_arg": "versionCodeOverride", "package_name": "com.hereliesaz.ideaz", "build_command": "bash scripts/central-release-build.sh aab", "aab_glob": "app/build/outputs/bundle/play/*.aab", "mapping_file": "app/build/outputs/mapping/play/mapping.txt", "publish_on_push": True, "publish_default": True, "tracks": PLAY_TRACKS, "release_app_name": "IDEaz"},
    "9ee4ac3912b49da83bba40abd121f12eae09825b5ce25a32acbbc42e72506920": {"signing": "pem-chain", "chain_secret": "KEYSTORE_CHAIN", "java_version": "21", "google_services": "none", "inject_signing_args": False, "build_command": "bash scripts/central-release-build.sh apk", "artifact_glob": "app/build/outputs/universal/release/*.apk", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "persist_version": False, "app_name": "IDEaz"},

    # BarCodeNcrypt: KMP app, thin :app over :shared, no Firebase, no network. The app reads
    # KEYSTORE_PATH / KEYSTORE_PASSWORD / KEY_ALIAS / KEY_PASSWORD from the environment, which
    # the central build exports unprefixed. CI_RELEASE=true makes the build fail instead of
    # falling back to the debug key when signing is missing. version.properties carries
    # versionMajor/Minor/Patch/Build, the keys the central version step rewrites; -PversionBuild
    # may raise but never lower the code.
    "7e2589947ac5662d2fa61136bb131c8a413bbfdea5229f9850060ec0886d3098": {"signing": "raw-jks", "java_version": "21", "google_services": "none", "build_command": "CI_RELEASE=true ./gradlew :app:assembleRelease --no-daemon --stacktrace", "artifact_glob": "app/build/outputs/apk/release/*.apk", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "app_name": "BarCodeNcrypt"},
    "e9c5ba36a9b494bf92d79514d40dc97110d9331eeb2b7ec7060df8782501ce47": {"signing": "raw-jks", "java_version": "21", "google_services": "none", "package_name": "com.hereliesaz.barcodencrypt", "build_command": "CI_RELEASE=true ./gradlew :app:bundleRelease --no-daemon --stacktrace", "aab_glob": "app/build/outputs/bundle/release/*.aab", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "publish_on_push": True, "publish_default": True, "tracks": [{"track": "internal", "status": "completed"}], "release_app_name": "BarCodeNcrypt"},
    "2d029665f7809ab5218d583d5ad5b98ce5d85b9cc064831ed07a58bd3894af49": {**ILLUMERA_STREMIO_AARS, "signing": "raw-jks", "java_version": "21", "google_services": "none", "package_name": "com.hereliesaz.illumera", "version_arg": "versionCode", "build_command": "./gradlew :app:testDebugUnitTest :app:lintRelease :app:bundlePlay --no-daemon --stacktrace", "aab_glob": "app/build/outputs/bundle/play/*.aab", "mapping_file": "app/build/outputs/mapping/play/mapping.txt", "publish_on_push": True, "publish_default": True, "persist_version": False, "tracks": PLAY_TRACKS, "release_app_name": "illumera"},
    "4104c9193e797a14d126b161d4bca1da9e373c8033eb7293f5a5d0583744374f": {**ILLUMERA_STREMIO_AARS, "signing": "raw-jks", "java_version": "21", "google_services": "none", "build_command": "./gradlew :app:assembleRelease --no-daemon --stacktrace -PversionCode=\"$ANDROID_VERSION_CODE\" -PversionName=\"$VERSION\"", "artifact_glob": "app/build/outputs/apk/release/*.apk", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "persist_version": False, "app_name": "illumera"},
    "e02a72a6cc15e9eee828c04ba812cca236b4326e471c55c67816e18d0940ecba": {"signing": "raw-jks", "java_version": "21", "google_services": "none", "inject_signing_args": True, "package_name": "com.hereliesaz.cleanunderwear", "build_command": "./gradlew :app:bundleRelease --no-daemon --stacktrace", "aab_glob": "app/build/outputs/bundle/release/*.aab", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "publish_on_push": True, "publish_default": True, "tracks": PLAY_TRACKS, "release_app_name": "CleanUnderwear"},
    # SmartFolders: R8 mapping is produced by :app:bundleRelease; Play publishes only on manual dispatch.
    "1d1e6671ad020a4d4c0b7ef2c73d161414f626fa17539177d4c02e18baf51c30": {"signing": "raw-jks", "java_version": "21", "google_services": "none", "inject_signing_args": True, "package_name": "com.hereliesaz.smartfolders", "build_command": "./gradlew :app:bundleRelease --no-daemon --stacktrace", "aab_glob": "app/build/outputs/bundle/release/*.aab", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "publish_on_push": False, "publish_default": True, "tracks": PLAY_TRACKS, "release_app_name": "Smart Folders"},
    # CleanUnderwear has no Firebase or ARCore consumers; only the signing key is needed.
    "8480e31ce0d826d69298f8fe2d1ba17d4c5860bd8384a80c1bd0ec625ba61e7c": {"signing": "raw-jks", "java_version": "21", "google_services": "none", "inject_signing_args": True, "build_command": "./gradlew :app:assembleRelease --no-daemon --stacktrace", "artifact_glob": "app/build/outputs/apk/release/*.apk", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "persist_version": False, "app_name": "CleanUnderwear"},
    # SmartFolders: single :app module, no flavors; version.properties is the version source.
    "e31ad06861f0a692bad1aaf298e903a49b296bdce51b64a1274e545304edaffd": {"signing": "raw-jks", "java_version": "21", "google_services": "none", "inject_signing_args": True, "build_command": "./gradlew :app:assembleRelease --no-daemon --stacktrace", "artifact_glob": "app/build/outputs/apk/release/*.apk", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "persist_version": False, "app_name": "Smart Folders"},
    # camera-unroll (Compose Multiplatform; :composeApp reads -PversionCode / -PversionCodeOverride / -PversionName).
    "b34709045b554c7da6641350bf3161e94e4a0aa66f1bedb27ee084c24947a104": {"signing": "raw-jks", "java_version": "17", "google_services": "none", "inject_signing_args": True, "build_command": "./gradlew :composeApp:assembleRelease --no-daemon --stacktrace -PversionName=\"$VERSION\"", "artifact_glob": "composeApp/build/outputs/apk/release/*.apk", "mapping_file": "composeApp/build/outputs/mapping/release/mapping.txt", "persist_version": False, "app_name": "Camera Unroll"},
    # stencil-artist (Compose Multiplatform; the application is :androidApp, which reads
    # -PversionCode / -PversionName and falls back to version.properties). R8 is off, so no mapping file.
    "e4f9b2089ad57815c39095c220f29dcdc9fc835477bc070c55a44503b29aaa2a": {"signing": "raw-jks", "java_version": "17", "google_services": "none", "inject_signing_args": True, "build_command": "./gradlew :androidApp:assembleRelease --no-daemon --stacktrace -PversionCode=\"$ANDROID_VERSION_CODE\" -PversionName=\"$VERSION\"", "artifact_glob": "androidApp/build/outputs/apk/release/*.apk", "persist_version": False, "app_name": "Stencil Artist"},
    # HereLiesAz/clappiest (single :app module). Upload key as KEYSTORE_PRIVATE + KEYSTORE_CHAIN in the
    # clappiest environment. R8 is on, so mapping.txt exists.
    "7e1f7b2df929fc1820ccd163a0f848e35fda67d4aac85a3c4ff7f62573423551": {"signing": "pem-chain", "java_version": "21", "google_services": "none", "inject_signing_args": True, "package_name": "com.hereliesaz.clappiest", "build_command": "./gradlew :app:bundleRelease --no-daemon --stacktrace", "aab_glob": "app/build/outputs/bundle/release/*.aab", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "publish_on_push": True, "publish_default": True, "tracks": PLAY_TRACKS, "release_app_name": "Clappiest"},
    "81f3a76fdf8177d03e7c7eedea2f86815ef85971bb30afb1fc24a3e6c722d111": {"signing": "pem-chain", "chain_secret": "KEYSTORE_CHAIN", "java_version": "21", "google_services": "none", "inject_signing_args": True, "build_command": "./gradlew :app:assembleRelease --no-daemon --stacktrace", "artifact_glob": "app/build/outputs/apk/release/*.apk", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "persist_version": False, "app_name": "Clappiest"},
    "fd7179563bcfcc2c558c9985f18bd15e15d1952fa910b846fe7713eae782408f": {"signing": "pem-chain", "java_version": "21", "google_services": "raw", "require_google_services": True, "inject_signing_args": True, "package_name": "com.hereliesaz.graffux", "pre_build_command": "rustup target add aarch64-linux-android armv7-linux-androideabi", "build_command": "./gradlew :app:bundleRelease -Pgraffux.wgpu.require=true --no-daemon --stacktrace", "aab_glob": "app/build/outputs/bundle/release/*.aab", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "publish_on_push": True, "publish_default": True, "tracks": PLAY_TRACKS, "release_app_name": "Graffux"},
    "cfe7dd1864cf73f23cbd4f295fc87e0ee8e66e479c0339289834d3743bd3905b": {"signing": "pem-chain", "chain_secret": "KEYSTORE_CHAIN", "java_version": "21", "google_services": "raw", "require_google_services": True, "package_name": "com.hereliesaz.graffux", "inject_signing_args": True, "build_command": "rustup target add aarch64-linux-android armv7-linux-androideabi && ./gradlew :app:assembleRelease -Pgraffux.wgpu.require=true --no-daemon --stacktrace", "artifact_glob": "app/build/outputs/apk/release/*.apk", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "persist_version": False, "app_name": "Graffux"},
    "f5d79117171d76ee365f4ac21a2b78228b239139d8d9cf59ec0a9bd9ee0db37d": {"signing": "pem-chain", "pem_legacy": True, "java_version": "21", "google_services": "raw", "inject_signing_args": True, "package_name": "com.hereliesaz.logkitty", "build_command": "./gradlew :app:bundleRelease --no-daemon --stacktrace", "aab_glob": "app/build/outputs/bundle/release/*.aab", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "ad_id_check": True, "persist_version": False, "publish_on_push": True, "publish_default": True, "tracks": PLAY_TRACKS, "release_app_name": "LogKitty"},
    "ff26ec1fb2f58be57c00f7a9fe121d49ae2d572148764f71055dec1b239e39d9": {"signing": "pem-chain", "chain_secret": "KEYSTORE_CHAIN", "java_version": "21", "google_services": "raw", "inject_signing_args": True, "build_command": "./gradlew :app:packageReleaseUniversalApk --no-daemon --stacktrace", "artifact_glob": "app/build/outputs/apk_from_bundle/release/*.apk", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "persist_version": False, "app_name": "LogKitty"},
    "068a7a9a72ccdf8fbac63c554b26c020ec65dbe641172660cdcf4c59ec2716e5": {"signing": "pem-chain", "java_version": "21", "google_services": "none", "inject_signing_args": True, "package_name": "com.hereliesaz.sirmatchalot", "test_command": "./gradlew testDebugUnitTest --build-cache", "build_command": "./gradlew :app:bundleRelease --no-daemon --stacktrace", "aab_glob": "app/build/outputs/bundle/release/*.aab", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "publish_on_push": True, "publish_default": True, "tracks": PLAY_TRACKS, "release_app_name": "Sir Match-a-Lot"},
    "8c83b076ae5f68fc1e4309f1b942a30afad2be6f8f5ba6359e2b67b372027322": {"signing": "pem-chain", "chain_secret": "KEYSTORE_CHAIN", "java_version": "21", "google_services": "none", "inject_signing_args": True, "test_command": "./gradlew testDebugUnitTest --build-cache", "build_command": "./gradlew :app:assembleRelease --no-daemon --stacktrace", "artifact_glob": "app/build/outputs/apk/release/*.apk", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "persist_version": False, "app_name": "Sir Match-a-Lot"},
    "02db3644ad2cb6dda28a37c0226802872ce9670073e3be40ac705092a23db6f6": {"signing": "pem-chain", "java_version": "21", "google_services": "none", "inject_signing_args": True, "package_name": "com.hereliesaz.click", "build_command": "./gradlew :app:bundleRelease --no-daemon --stacktrace", "aab_glob": "app/build/outputs/bundle/release/*.aab", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "publish_on_push": True, "publish_default": True, "tracks": PLAY_TRACKS, "release_app_name": "Click"},
    "465d3ade7631f4fa8395951316b1eb88d4a5c0a54313be1068417c3d90b1085c": {"signing": "pem-chain", "chain_secret": "KEYSTORE_CHAIN", "java_version": "21", "google_services": "none", "inject_signing_args": True, "build_command": "./gradlew :app:assembleRelease --no-daemon --stacktrace", "artifact_glob": "app/build/outputs/apk/release/*.apk", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "persist_version": False, "app_name": "Click"},
    "e8e02324dee6816c38b4d1c042ca463f6918ade0bf3ebed3c94f385e1dca1d1b": {"signing": "raw-jks", "java_version": "21", "google_services": "none", "inject_signing_args": True, "package_name": "com.hereliesaz.wavefrom", "build_command": "./gradlew :app:bundleRelease --no-daemon --stacktrace", "aab_glob": "app/build/outputs/bundle/release/*.aab", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "publish_on_push": True, "publish_default": True, "tracks": PLAY_TRACKS, "release_app_name": "WaveFrom"},
    "aacfe59fcc6db506f1ec38a106c1a6b93789902edc33668b4c935040939a2694": {"signing": "raw-jks", "java_version": "21", "google_services": "none", "inject_signing_args": True, "build_command": "./gradlew :app:assembleRelease --no-daemon --stacktrace", "artifact_glob": "app/build/outputs/apk/release/*.apk", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "persist_version": False, "app_name": "WaveFrom"},
    "7a7be2c62c438ffd9da17d53b0a434a6954f71f28892375059704ce70f660d78": {"signing": "pem-chain", "java_version": "21", "google_services": "none", "inject_signing_args": True, "package_name": "com.hereliesaz.lamplight", "build_command": "./gradlew :androidApp:bundleRelease --no-daemon --stacktrace", "aab_glob": "androidApp/build/outputs/bundle/release/*.aab", "mapping_file": "androidApp/build/outputs/mapping/release/mapping.txt", "publish_on_push": True, "publish_default": True, "tracks": PLAY_TRACKS, "release_app_name": "Lamplight"},
    "e8662ef790000809bc906ffab8f356009ea661d8cc6db99a64b94d7f0af2a533": {"signing": "pem-chain", "chain_secret": "KEYSTORE_CHAIN", "java_version": "21", "google_services": "none", "inject_signing_args": True, "build_command": "./gradlew :androidApp:assembleRelease --no-daemon --stacktrace", "artifact_glob": "androidApp/build/outputs/apk/release/*.apk", "mapping_file": "androidApp/build/outputs/mapping/release/mapping.txt", "persist_version": False, "app_name": "Lamplight"},
    "56aed18f0f8622ba8e2a36d4c9dfb07fb172e5eb87771aa2210cfc38f1ebe18a": {"signing": "pem-chain", "java_version": "21", "google_services": "none", "inject_signing_args": True, "package_name": "com.hereliesaz.reup", "build_command": "./gradlew :app:bundleRelease --no-daemon --stacktrace", "aab_glob": "app/build/outputs/bundle/release/*.aab", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "publish_on_push": True, "publish_default": True, "tracks": PLAY_TRACKS, "release_app_name": "ReUp"},
    "57b8630e4ef406195f2679abd1ce8165213ddddb1f068ccd47692c090b20d6d6": {"signing": "pem-chain", "chain_secret": "KEYSTORE_CHAIN", "java_version": "21", "google_services": "none", "inject_signing_args": True, "build_command": "./gradlew :app:assembleRelease --no-daemon --stacktrace", "artifact_glob": "app/build/outputs/apk/release/*.apk", "mapping_file": "app/build/outputs/mapping/release/mapping.txt", "persist_version": False, "app_name": "ReUp"},
    # Reviewed Infinite Prompts desktop trigger: standalone desktop project shares the Android Gradle wrapper.
    "68f16ede7baf6728a658467baaf49a6b21c696ed26c6e5b17eacd377252b7f2e": {
      "serialize": True,
      "version_contract": True,
      "prepare_command": "test -n \"${VERSION:-}\" || { echo \"::error::canonical version missing\" >&2; exit 1; }\nbase=\"$VERSION_MAJOR.$VERSION_MINOR.$VERSION_PATCH\"\necho \"version=$VERSION\" >> \"$GITHUB_OUTPUT\"\necho \"tag=v$base\" >> \"$GITHUB_OUTPUT\"",
      "matrix": {
        "include": [
          {
            "os": "ubuntu-latest",
            "java_version": "21",
            "gradle": True,
            "artifact_name": "infinite-prompts-desktop-linux-amd64",
            "prepare": "sudo apt-get update && sudo apt-get install -y fakeroot",
            "build": "chmod +x android/gradlew && ./android/gradlew -p desktop test packageDeb -PversionNameOverride=\"$RELEASE_VERSION\" --no-daemon --stacktrace && mkdir -p dist && for f in desktop/build/compose/binaries/main/deb/*.deb; do test -f \"$f\" && cp \"$f\" \"dist/InfinitePrompts-$RELEASE_VERSION-linux-amd64.deb\" || exit 1; done",
            "artifact_path": "dist/*"
          },
          {
            "os": "macos-latest",
            "java_version": "21",
            "gradle": True,
            "artifact_name": "infinite-prompts-desktop-macos-arm64",
            "prepare": "",
            "build": "chmod +x android/gradlew && ./android/gradlew -p desktop test packageDmg -PversionNameOverride=\"$RELEASE_VERSION\" --no-daemon --stacktrace && mkdir -p dist && for f in desktop/build/compose/binaries/main/dmg/*.dmg; do test -f \"$f\" && cp \"$f\" \"dist/InfinitePrompts-$RELEASE_VERSION-macos-arm64.dmg\" || exit 1; done",
            "artifact_path": "dist/*"
          },
          {
            "os": "macos-15-intel",
            "java_version": "21",
            "gradle": True,
            "artifact_name": "infinite-prompts-desktop-macos-x86_64",
            "prepare": "",
            "build": "chmod +x android/gradlew && ./android/gradlew -p desktop test packageDmg -PversionNameOverride=\"$RELEASE_VERSION\" --no-daemon --stacktrace && mkdir -p dist && for f in desktop/build/compose/binaries/main/dmg/*.dmg; do test -f \"$f\" && cp \"$f\" \"dist/InfinitePrompts-$RELEASE_VERSION-macos-x86_64.dmg\" || exit 1; done",
            "artifact_path": "dist/*"
          },
          {
            "os": "windows-latest",
            "java_version": "21",
            "gradle": True,
            "shell": "pwsh",
            "artifact_name": "infinite-prompts-desktop-windows-x64",
            "build": "./android/gradlew.bat -p desktop test packageMsi \"-PversionNameOverride=$env:RELEASE_VERSION\" --no-daemon --stacktrace; if ($LASTEXITCODE) { exit $LASTEXITCODE }; New-Item -ItemType Directory -Force dist | Out-Null; $files = @(Get-ChildItem desktop/build/compose/binaries/main/msi/*.msi); if ($files.Count -ne 1) { throw \"Expected one MSI\" }; Copy-Item $files[0].FullName \"dist/InfinitePrompts-$env:RELEASE_VERSION-windows-x64.msi\"",
            "artifact_path": "dist/*"
          }
        ]
      },
      "allow_partial": False,
      "release_when": "always",
      "tag_mode": "prepare-output",
      "force_tag": False,
      "prerelease": True,
      "release_name_prefix": "Infinite Prompts",
      "title_template": "Infinite Prompts $VERSION",
      "body_template": "Infinite Prompts desktop installers from commit $BUILD_SHA. Unsigned Windows, Linux and Intel/Apple Silicon macOS packages."
    },
    # HereLiesAz/Burning-iBridge Compose Desktop: native Linux + macOS releases on main merges.
    "fd6bc817807cbaf9fab75f5967941c6e54b27d6418cd6743c456b1a1074e6953": {
      "serialize": True,
      "prepare_command": "set -euo pipefail\nvalue() { grep \"^$1=\" version.properties | cut -d= -f2 | tr -d \"\\r \"; }\nbase=\"$(value versionMajor).$(value versionMinor).$(value versionPatch)\"\nbuild=\"${TARGET_RUN_NUMBER:-$GITHUB_RUN_NUMBER}\"\nversion=\"$base.$build\"\necho \"version=$version\" >> \"$GITHUB_OUTPUT\"\necho \"tag=$version\" >> \"$GITHUB_OUTPUT\"",
      "matrix": {
        "include": [
          {
            "os": "ubuntu-22.04",
            "java_version": "21",
            "artifact_name": "burning-ibridge-linux-amd64",
            "prepare": "sudo apt-get update && sudo apt-get install -y fakeroot binutils",
            "build": "bash launch.sh test packageDeb createDistributable -PdesktopPackageVersion=1.1.${RELEASE_VERSION##*.} --no-daemon --stacktrace && bash scripts/verify-runtime-modules.sh && mkdir -p dist && for f in build/compose/binaries/main/deb/*.deb; do test -f \"$f\" && cp \"$f\" \"dist/Burning-iBridge-${RELEASE_VERSION}-linux-amd64.deb\"; done && test -d build/compose/binaries/main/app && tar -C build/compose/binaries/main/app -czf \"dist/Burning-iBridge-${RELEASE_VERSION}-linux-portable-amd64.tar.gz\" .",
            "artifact_path": "dist/*"
          },
          {
            "os": "macos-latest",
            "java_version": "21",
            "artifact_name": "burning-ibridge-macos-arm64",
            "build": "bash launch.sh test packageDmg -PdesktopPackageVersion=1.1.${RELEASE_VERSION##*.} --no-daemon --stacktrace && bash scripts/verify-runtime-modules.sh && mkdir -p dist && for f in build/compose/binaries/main/dmg/*.dmg; do test -f \"$f\" && cp \"$f\" \"dist/Burning-iBridge-${RELEASE_VERSION}-macos-arm64.dmg\"; done",
            "artifact_path": "dist/*"
          },
          {
            "os": "macos-15-intel",
            "java_version": "21",
            "artifact_name": "burning-ibridge-macos-x86_64",
            "build": "bash launch.sh test packageDmg -PdesktopPackageVersion=1.1.${RELEASE_VERSION##*.} --no-daemon --stacktrace && bash scripts/verify-runtime-modules.sh && mkdir -p dist && for f in build/compose/binaries/main/dmg/*.dmg; do test -f \"$f\" && cp \"$f\" \"dist/Burning-iBridge-${RELEASE_VERSION}-macos-x86_64.dmg\"; done",
            "artifact_path": "dist/*"
          }
        ]
      },
      "allow_partial": False,
      "release_when": "always",
      "tag_mode": "prepare-output",
      "prerelease": True,
      "release_name_prefix": "Burning-iBridge",
      "title_template": "Burning-iBridge $VERSION",
      "body_template": "Burning-iBridge Linux and macOS desktop installers from commit $BUILD_SHA. Includes Linux (.deb plus portable .tar.gz) and macOS (.dmg) for Intel and Apple Silicon. Experimental unsigned builds; on macOS use System Settings to approve launch when necessary. palera1n/ipsw binaries are installed at runtime with SHA-256 verification."
    },
    # HereLiesAz/sir-match-a-lot desktop (Compose Desktop module :desktopApp): .msi, .dmg (arm64 + x86_64), .deb.
    "954da55c4f56dca0fff3cd1e01e7ca2fc3105be9ae6891e72cf005d7af5987f0": {"serialize": True, "prepare_command": "v() { grep \"^$1=\" version.properties | cut -d= -f2 | tr -d '\\r '; }\nbase=\"$(v versionMajor).$(v versionMinor).$(v versionPatch)\"\nversion=\"$base.${TARGET_RUN_NUMBER:-$GITHUB_RUN_NUMBER}\"\necho \"version=$version\" >> \"$GITHUB_OUTPUT\"\necho \"tag=v$base\" >> \"$GITHUB_OUTPUT\"", "matrix": {"include": [{"os": "ubuntu-latest", "java_version": "21", "gradle": True, "artifact_name": "sirmatchalot-desktop-linux", "prepare": "sudo apt-get update && sudo apt-get install -y fakeroot", "build": "chmod +x gradlew && ./gradlew :desktopApp:packageDeb --no-daemon --stacktrace && mkdir -p dist && for f in desktopApp/build/compose/binaries/main/deb/*.deb; do cp \"$f\" \"dist/SirMatchALot-$RELEASE_VERSION-linux-amd64.deb\"; done", "artifact_path": "dist/*"}, {"os": "macos-latest", "java_version": "21", "gradle": True, "artifact_name": "sirmatchalot-desktop-macos-arm64", "build": "chmod +x gradlew && ./gradlew :desktopApp:packageDmg --no-daemon --stacktrace && mkdir -p dist && for f in desktopApp/build/compose/binaries/main/dmg/*.dmg; do cp \"$f\" \"dist/SirMatchALot-$RELEASE_VERSION-macos-arm64.dmg\"; done", "artifact_path": "dist/*"}, {"os": "macos-15-intel", "java_version": "21", "gradle": True, "artifact_name": "sirmatchalot-desktop-macos-x86_64", "build": "chmod +x gradlew && ./gradlew :desktopApp:packageDmg --no-daemon --stacktrace && mkdir -p dist && for f in desktopApp/build/compose/binaries/main/dmg/*.dmg; do cp \"$f\" \"dist/SirMatchALot-$RELEASE_VERSION-macos-x86_64.dmg\"; done", "artifact_path": "dist/*"}, {"os": "windows-latest", "java_version": "21", "gradle": True, "shell": "pwsh", "artifact_name": "sirmatchalot-desktop-windows", "prepare": "choco install wixtoolset --no-progress -y", "build": "./gradlew.bat :desktopApp:packageMsi --no-daemon --stacktrace; if ($LASTEXITCODE) { exit $LASTEXITCODE }; New-Item -ItemType Directory -Force dist | Out-Null; Get-ChildItem desktopApp/build/compose/binaries/main/msi/*.msi | ForEach-Object { Copy-Item $_.FullName \"dist/SirMatchALot-$env:RELEASE_VERSION-windows-x64.msi\" }", "artifact_path": "dist/*"}]}, "allow_partial": True, "release_when": "always", "tag_mode": "prepare-output", "force_tag": False, "prerelease": False, "release_name_prefix": "Sir Match-a-Lot", "title_template": "Sir Match-a-Lot $VERSION", "body_template": "Sir Match-a-Lot desktop installers built from commit $BUILD_SHA: Windows (.msi), macOS (.dmg for Apple silicon and Intel), Linux (.deb). The builds are unsigned: on macOS right-click the app and choose Open the first time; on Windows choose More info then Run anyway if SmartScreen asks."},
}

GENERAL_CURATED_NAMES: Final[dict[str, str]] = {
    ".github/workflows/jules-glee.yml": "Glee Audit",
    ".github/workflows/context-backup.yml": "Context Backup",
    ".github/workflows/clear-cache.yml": "Clear Gradle Cache",
}

# A reviewed source can use an existing curated implementation instead of a
# repository-specific executor.
CURATED_SOURCE_OVERRIDES: Final[dict[str, str]] = {
    "511f95a3edaf45d4d2f50b83a2e345eda49ef43d4ad4e9194f60af7cf7591d9a": ".github/workflows/clear-cache.yml",
}

# These were inspected individually. They are not alternate implementations of
# useful automation; they are disabled, malformed, placeholders, or one-shot
# temporary scaffolding. Registry sources remain as history after removal.
OBSOLETE_WORKFLOWS: Final[dict[tuple[str, str], str]] = {
    ("hereliesaz/azphalt", ".github/workflows/publish-package.yml"): "superseded by release.yml; the canonical release now falls back to staged/backoff publication after a partial or rate-limited publish",
    ("hereliesaz/azphalt", ".github/workflows/publish-staged.yml"): "superseded by release.yml; staged publication is now the automatic resilient fallback inside the canonical release action",
    ("hereliesaz/fluttertest", ".github/workflows/android_ci_jules.yml"): "superseded by the Flutter-native CI workflow, which builds the same debug APK through the correct Flutter toolchain",
    ("hereliesaz/ideaz", ".github/workflows/antigravity-branch-manager.yml"): "disabled no-op: the job is hard-disabled pending a valid Gemini key",
    ("hereliesaz/ideaz", ".github/workflows/antigravity-issue-handler.yml"): "disabled no-op: the job is hard-disabled pending a valid Gemini key",
    ("hereliesaz/hereliesaz.github.io", ".github/workflows/dependency-submission-disable.yml"): "dummy workflow whose only trigger is a branch literally named disabled",
    ("hereliesaz/cleanunderwear", ".github/workflows/dependabot.yml"): "malformed Dependabot configuration placed in Actions instead of .github/dependabot.yml",
    ("hereliesaz/illumera", ".github/workflows/temp-dispatch-release.yml"): "temporary one-shot release dispatcher",
    ("hereliesaz/illumera", ".github/workflows/temp-recent-review-fixes.yml"): "temporary one-shot review cleanup that removes itself after use",
    ("hereliesaz/spybomb", ".github/workflows/blank.yml"): "unchanged GitHub hello-world starter workflow",
    ("hereliesaz/cleanunderwear", ".github/workflows/jules-agent.yml"): "placeholder that only echoes that Jules is not configured",
    ("hereliesaz/cleanunderwear", ".github/workflows/jules-auto-merge.yml"): "placeholder that only echoes that Jules is not configured",
    ("hereliesaz/theguillotine", ".github/workflows/jules-agent.yml"): "placeholder that only echoes that Jules is not configured",
    ("hereliesaz/theguillotine", ".github/workflows/jules-auto-merge.yml"): "placeholder that only echoes that Jules is not configured",
    ("hereliesaz/theguillotine", ".github/workflows/extensions.yml"): "stale workflow: the extensions/ tree was removed from Guillotine, so every run fails before npm can start",
    ("hereliesaz/click", ".github/workflows/release.yml"): "starter release template that publishes a debug APK and says it should be a release build",
    ("hereliesaz/fluttertest", ".github/workflows/release.yml"): "starter release template that publishes a debug APK and says it should be a release build",
    ("hereliesaz/cuedetat", ".github/workflows/android-release-apk.yml"): "superseded by release.yml, which handles both push and manual signed Foss releases for this repository",
    ("hereliesaz/azphalt", ".github/workflows/android-release-apk.yml"): "superseded by app-release.yml, the repository's unified one-version/every-artifact release pipeline",
}

TEMPORARY_CONTROLLER_WORKFLOWS: Final[set[str]] = {
    ".github/workflows/repair-guillotine-release.yml",
    ".github/workflows/repair-release-centralization.yml",
    ".github/workflows/emergency-concurrency-fix.yml",
    ".github/workflows/migrate-repository-workflows.yml",
    ".github/workflows/migrate-semantic-library.yml",
    ".github/workflows/migrate-semantic-purpose.yml",
}


def semantic_override_for_source(source_sha256: str) -> str | None:
    for path, rule in SEMANTIC_WORKFLOWS.items():
        if source_sha256 in rule["source_hashes"]:
            return path
    return None


def curated_override_for_source(source_sha256: str) -> str | None:
    return CURATED_SOURCE_OVERRIDES.get(source_sha256)


def reviewed_override_for_source(source_sha256: str) -> str | None:
    return curated_override_for_source(source_sha256) or semantic_override_for_source(source_sha256)


def workflow_display_name(path: str) -> str:
    rule = SEMANTIC_WORKFLOWS.get(path)
    if rule:
        return str(rule["name"])
    return GENERAL_CURATED_NAMES[path]


def canonical_hash(path: str) -> str:
    return str(SEMANTIC_WORKFLOWS[path]["canonical_hash"])


def uses_target_repository_name(path: str) -> bool:
    return path in SEMANTIC_WORKFLOWS or path in GENERAL_CURATED_NAMES


def purpose_profile_for_source(source_sha256: str) -> dict[str, object] | None:
    profile = PURPOSE_PROFILES.get(source_sha256)
    return dict(profile) if profile else None


def uses_purpose_profile(path: str) -> bool:
    rule = SEMANTIC_WORKFLOWS.get(path)
    return bool(rule and rule.get("generalized"))
