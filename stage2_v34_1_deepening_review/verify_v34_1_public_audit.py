"""Read-only offline audit. Run with Python 3.9+ from any directory."""

from pathlib import Path
from collections import Counter
import hashlib, json, csv, re, math, ast

if not __debug__:
    raise RuntimeError("Run without optimization")
root = Path(__file__).resolve().parent


def path(pattern):
    (p,) = root.glob(pattern)
    return p


def data(pattern):
    return json.loads(path(pattern + "*.json").read_text(encoding="utf8"))


def table(pattern):
    with path(pattern + "*.csv").open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def sha(b):
    return hashlib.sha256(b).hexdigest()


locks = dict(
    public_release="hold",
    external_model_input="hold",
    human_audit_status="pending",
    approved=False,
)


def privacy():
    files = {
        "P0A2/frozen_tier2_ck_32slot_manifest_sanitized.json": "6443710bfda67a5acbe313c2fe5310fab1015e49c649ce4e45770793f4e375ba",
        "P0A2/primary_target_selection_sanitized.json": "3a58fbad93bd90e9793bc2fad8f8ce60fdc2df8aa743f1bc982958e96f67957f",
        "P0A2/report.md": "0ee6e5001fa849e96ce9b9cb0ab3e63fc2c249fd0cfb8c7a336ada04ec22c9f6",
        "P0B/b6_isolation.json": "1002b7029290361cdc1ba44859b24182632d7dc07187297d5e83093a7f078590",
        "P0B/b6_summary_sanitized.json": "b1feca339219c4349481de276ea8bb4ec3f0f6cf1ccbf3d454a7c2164af85d05",
        "P0B/b6_tier1_tier2_comparison.csv": "68bf12cb92bd11cce729e86a90aa4e919e2fc627a3acebbd39c69542a1bd7ad6",
        "P0B/m2plus_vs_m3_clean_decomposition_sanitized.json": "a70aa692c29795156848fd4a81cf809729cb3eb443f0c82aed249389c795d002",
        "P0B/m2plus_vs_m3_decomposition.csv": "a9566f48da31607ae1349f90e51fc30c2e2b08ae8bff1af1ac2c558b4651a598",
        "P0B/report.md": "5726a0102c8839b0baf76f20dea9b118dfbbe8a34d4d56e1e5e4392567bfb405",
        "P0B/t5_upstream_funnel.csv": "d9c167f6982435a0d144f6184bedabdb990f18b96d05fae10259b1c758c9c709",
        "P0B/t5_upstream_funnel.json": "9613c933b331399982006d03fcac71a91c0b84d3cbbe5a6983a0312bd7154e48",
        "P0C/bcrop_baselines.csv": "f64560bcea9dcce9960608f6e12d7ba1034b71eaddac1feb2f13937dbed165ad",
        "P0C/bcrop_complexity_residuals.csv": "a31a6c5a054cea91ba785df56311637f91062e98116e1a8f5aa0d7429ead51f0",
        "P0C/bcrop_triplets_summary_sanitized.json": "f931751ba399160a46ede706e6ef03ae068837a95fd432da084c5f9e5a95fae5",
        "P0C/report.md": "f0ac7e78f4351f76f67fb74ff8597a960c98e8e98f5a018825318efd6019f579",
        "P0C/t4_family_level_and_protocol_audit_sanitized.json": "29e7e86c067e97a78db95d78a2102f9bf5828bdc3f9434291764f6ebf842664b",
        "P0D/ablation_5x4_blind192.csv": "30a2e35526572a3dc87782931c01962788525b4068da6601dd28d90d7b9f628b",
        "P0D/ablation_5x4_summary.json": "31a37392185280f8ac4515a6b4c9652599a3465ac74e11480066e3999450e4c3",
        "P0D/frozen_strategies_manifest.json": "85ddfb54c928f679f710364b4b0d91d3c3c37f6a46d0939797702607d93f5d03",
        "P0D/real_submissions_sensitivity_144_sanitized.json": "9658e3f20d48ef941e35d5baa6600aaf6135a9d9bfeb6046ba1adcfe26da2487",
        "P0D/report.md": "cf45445baa4665fc07928b3bd2655d4dfe9954af90dfbfb2be68f2218af42d08",
        "P0D/strategies.py": "8fbfab19010bda7da792def0738d9a39e8ec7b5987d48ad6f8cabaf56a311315",
        "P0D2/domain_safe_sensitivity_144_sanitized.json": "291ab3add640494edd6087a2145cbda0d9ade166bc5eae28d2af64df03918a00",
        "P0D2/domain_safe_summary.json": "4eb93bfeb7e9c6afd41588f63a5237233868556a90c358128f167a9d8051e038",
        "P0D2/report.md": "b9b8703a7d42b39ce93fef1bc8aa52d6d83aaf79e23b473ffdbfc383598fbb25",
        "T7A/report.md": "4e69968da3e70283dbcece0e4b380836b13933d19d92e7c793a7e487689481e5",
        "T7A/tier2_gemini_76slot_results_sanitized.csv": "9698839c9b6ea2f55dabf15cd9c5bc3834265defe73186f0962220d815b3a51f",
        "T7A/tier2_gemini_76slot_summary_sanitized.json": "3dec64e54ace027030a9e6637b2f135d37c0994ed8b0e270acdc1f661807f542",
        "T7B/report.md": "24215ba284c72685884d0f51282b9b9f304fcc6825c59d78f30f222c4058a2d6",
        "T7B/tier2_openai_76slot_results_sanitized.csv": "012956b159facd957452664b5bfc6d36aee29a917f8da8b4ca4f2789c4d5d896",
        "T7B/tier2_openai_76slot_summary_sanitized.json": "eb3142c981b40457650eb1b39a6a908c50de55e6449b1d2b50063ae07cfd155d",
        "V3.4.1_DEEPENING_REPORT.md": "885ec8f3297950a4b86238980bb71b5d2e73bfc694a806acd1726cb657b4ea95",
        "t7_matched_comparison.json": "bdc48fd6617ebdfd060382e8058e142bc632407989d189bf751a85dabf755267",
    }
    deny = set(
        [
            "02993891dab1b45e198c5f1099cfebcdd6e1734dad2652d61f9012de4cbd4465",
            "03523623f188760976bd196f0439853cce2c528e529f911db1d04ab1c4f2748c",
            "05c117e79d66e938a1ab05b6d71b11c7387c605ed1e6195985afbce99e2c6343",
            "060661e15b06b01b310cd3c3e1c075343a3c5c0d5fb691d1d81cfdb23ef84bee",
            "0627629915a979beb5b31f15622bcbd391f4bcb1584bcfb38fecdc5e46e7ee87",
            "0723f05e82b3fed88cc178aaed9c8df518f6b8b175b300db9ac27f339b57d189",
            "09083091b8aecfae045874a9397dd68a190b420585ad7e2411313f0010f21323",
            "09fcb7b5937f5150be98de3f81036c6ce6c023db0a1458625b73960bd143edfd",
            "0a0cd75a3fdb6faf5d35f1a955c09638dba06d54975c3fe8e8fbc5a61290e336",
            "0afe9f29127d7937c10b37bcfb40398861dffff937e70363ceaa13abd18da7c6",
            "0dafa2ba899fab438dbfa8eaca3f88b3c0427dcad0adfed353997427d67fd8a5",
            "0e40b7de7d4c9c2fbdb39695c326ee53eb81ba87df1acd0b8183542260b96318",
            "152ee2dd972502e96836fb6c8453428803fb110e2ad3aa075dbf6cb0e0e93bc1",
            "1650fab1404033a8735d77f05d4c3c22bec0326554e100ed9f87886f40594478",
            "17ae7041b0f41edbdb741d57eb2fdfb9d851265d8dfa0b1f90a717a095b9da85",
            "17fc60a3d5450914959539eef1353007bf0d97fdf5e406407b2b753deec60c86",
            "18cdf9fe6fc96086d5f025c568594466d5b74c3146f3b6c6a89b7b1ea1e07329",
            "19e088755366ab86f407f87eeff8672221dab78fcb3b74162117c425f06cec59",
            "1d6cca7adb900f8fbe48dd0ebd0d5fd79a2382360dc15f9a7f096e37b829d1ee",
            "1eb63088262606783ef0139111dd8f12a4974bf84d11f3d51e0cda94dacbc537",
            "1f537f848eac6bbd39bb7eb9481c5b37a78b6a3c1e4e8594ba5066b5e9a24cb0",
            "205d96211b01af61e106454a206cf070ba0f85fa9f1590d2a86005e4195f3b74",
            "20e02a2b5d0dd98647b0406d0ed5f89518c1fbf0ad3ae61f6e7ebbe386ea3bea",
            "20e96b004261526aeb2ac2b6377ca6be6c1ee5c2848121892f8d39cb4169878c",
            "2142beb5995899e2d4c47da84dee29fdd590e24a26b4b8e2cfe510c3d12bd1b1",
            "236dfcd192d5559d22a4efcac5151d029950499930432a3ea576f36939fafe10",
            "23afe169752e2e345d1752c5e37c034233891ae9723434adcf6be07c4aa851f0",
            "248f660321468041752d490750dfe0770d612b9a41b294ed030c3687e93f2552",
            "25a79fad07e64818cca640a866bead69e35c5d72daacfe381e3adb1ca350a2cd",
            "25c56fcea4539d8ce9031d0dddc9166febc8dc5dd73c1d1665a13d178d68305a",
            "262a8b7ecdc55e45c824fb0159e3deefe9224adaf2cdd5bfeb7e6b872bc8f1e9",
            "2680793b69795814c2eb29da23c05ee33fa30d177cd30de2236a917fa440a090",
            "26a96ac3b8c40911c806ef33a476dada1907e56bdb06ab6f33a9f90ad7ea2661",
            "289f4cc03fac7fd5619425805b86536bafb6335a92ddee5cd9d8af5c48ec20f2",
            "29f595affb8dce6d64a09159811f708891571e2f70345bdefe988600d2e8f1f2",
            "2a14cf9f52dd9983ee75611df3fbdcebfa8b698860595c1c5c5e55e20db01ba0",
            "2af47fb55fcaac7b49f83674c2a68789e3428558fcfe6743e54ca496c9e53e1d",
            "2f5d2a9313e376b19c087da7ba8b4ca9918e9e9f3e5a8532d68919ac8558d306",
            "32262ab53d26a74463311a6edc827ff64020065e76ca767b21041a95fdcbd650",
            "3305864d35dcc687bcb7ed5d2a16c15a8456da826222c2c00329d8af233852bf",
            "33c5cd2f34f43eba055fd612cdc32db6ad44eab456870d8cca2aaf91accbae5e",
            "3419ee086b190793bfab567f66ca27d26fbd83b7f0d943ad81a2a518d53cf2bd",
            "354ccb19204cf6d440bdb9e795e70157bdad6be38ec2851cc5ac3904ea6542eb",
            "367e0d38fedec24494d9adcc14eacf700b05da2f8ce855b16e0f23e135be9e0f",
            "37e2ccac7659b44dbb770ad35fed875926e33eba2cbb913ec522ed767019749e",
            "386b9d956a1d509988dad596bccb8b73c07a2e566784f7c13e8fca653c15c7d5",
            "39988d2802d2f3e8878b96631fc5d7e65d5499b33218a94acf1a659f03eec09e",
            "39ada414fabcb66e1e788d53e5a81dd499f141f3857df1d0bccdbe955c89324f",
            "3be412bac93093b2e43e1164e3d49ba97ed08a988149a422798dd94fdee82227",
            "3cbfaa7699c8b87e419b2a2bfcce4a95d8d49e825c2c3265c289b72bd2a5e40c",
            "3d192ddf4b6aa622834e7a86b9987332edebfe10ebba87d021f36a745cef2cb3",
            "3e759f1055ff9e416e30454d7435af97a334977f8ee1bb11f6f3a181a7772eaa",
            "3f456ba27d7b4b30959970aeee37a16052222155513dbc8058f16801d274481b",
            "3fd0f20e6d64cc76024e1ff3226d746a1dc3f3b6509ab51c85af3f9a1bb0cc4d",
            "420faf8647d2917f723a84895080bd029bc7a0fc2e087ea7b02c547724c2b126",
            "431e512df71bc224360fce076eb303b81be497a472fca9a154a08fe8d471fff8",
            "437324f64c5777858fcaa9a850931cfed85ac161def2ccfd4e5b043b0f731c3c",
            "43f4d5a297325aa686677a3e86376693bca9f90ff455522ae2d2e59f27bcf299",
            "45a26f5632ae9b308878e93fbd48006a60089de0f86b3650c6389f5522671b46",
            "49c774a730d3b8519373c182a352cc58805031e56ca5b861c9f0bcaf8490538b",
            "4b9b9b4b936e64875b4ece9a2827395018af82f850e6e8bc53aabe592700c7f8",
            "4c544c83e033e08f11ad1a2749a0ad868428d88173d9ff42a3ac8db65789c57d",
            "4cc9d2b168032af56e2bca314d6b493e1c5c02cd0e0a5589af036b59c5604c58",
            "50951a6c2009ce4ed2a244b17329f4a202c78f8d7fa5a840e0ccd8d523ad077c",
            "513f0507c80d875cdb7f765abb68c4c52f297cc86dd5315d935b410d2b576c51",
            "51c1f756ca0caab65cf64e0843ee76cdcab38700c1e78b84b4f76182abd3fe98",
            "528f6056d7d9ab0dab5183b9bae6ced09899afc5305e788013f92a53d8ab7f4f",
            "52b5ef98fde72b3f31cdb6c4ec477804f4c5f68df8d185138ca3678f404e8928",
            "52c137775df8253b99c600f8179504e68ec2b6ed26fc463d0ca29dad9485faf2",
            "5430190cfc66b2fdd3ee7ed8cfe326ff3bf5bba9ce009c7fee7415b4b0dbe3bd",
            "544df36d8353e28dc22734d39877272aace586b95372e2b07b6201bcfe4776b7",
            "545e4856768828c4be8cb53b895a8ae5bf95e41b266fd22365f7f8dbaa994e5d",
            "54d4f5857d2f0230d0842786abde6fcbab60bb831cf78bd9b0eef0d046720b53",
            "5538b7908ffd93fb4457a45c60dfdcb4f91c7432c4ecdb737cfb8d06fde583cd",
            "56fd8f1f7589826eb038b4d7eced58f1bbc656e056f13900baaf2affe4ccffd5",
            "58129e91d68b7fdbd079081cd08e451ac76a32b9702421c25b538d93a4d04ade",
            "5834451c1417e3d4f88dbcc548cd411777e635b7dc4539763d69826858a27222",
            "5b2d2e16149b445301208da9cb849d0c4b1aaa6f1d9974cded60006b50ae26d2",
            "5b3c76b3f9d80446e6b4a824694df0982f3577f25b805056801890d4ba75b44a",
            "5eca2c3dd996d04e8883d007a48ecdc8aa7ae5baa602c379252b38a087b1c2b2",
            "60c59d348fbac2112fe097a803bc95dabee295cda2b808625737d40f302c601a",
            "62bc19775ce9bce087250a213238bd43adbc8782021b9bfcb53d6a0ba1a397a1",
            "659268d4dcf213ab9c9561b7360b2c691d3e08cb7c55afa606f32e031a7a34b2",
            "68afd913174683d5a9ccdef9ffafd09e87fa15711ea2fad42179ff611ff527df",
            "6af8fa76bdc49cf169fe5826a7f6d20d0098c98432c806f8cc689e0ff442974b",
            "6bc35cdb4ef50dbd03d03da1b46ba175d1b7cf546b9b16c2a212539626619606",
            "6e57f301aaf399923da63839c0468272f1d63026be7dbcb6f5f68175f72760c4",
            "6e8cee3ec5e0f4e40e8d5502b13f2ee21d572460dc2ab03508ab639a5c481902",
            "6ef1a7a736d4d8bb49482a2ed12290ca4363c6fe8dbd272b30a75afb84a2ff43",
            "6f23c203361e57dd81ee455ebbaf3f5737a7902aa7f994c15b52604c114aa134",
            "71ae089275e5e65fda22dcbf50bb4d76ee349882d0524958fdb7143a34644197",
            "71c9d45c42823558248583bba568fdcc4daa9b7ebf6789cfeb52a0f48bc79eec",
            "7442d20f65513b28178f515eab33dbd176cbda192276c49c0c1b960f96708254",
            "74b8102e4e291a9b96c1126676fa64296c056af87d3939811f20f60464f58925",
            "74fe587935ca8e0be0eed4d34f8791a79c3c0197a9471ddc17e8d76f6e1d0dba",
            "75048629ec4ba2b9d6afe0d61ab3529a703212f2302d1f038b680c5cf87b5133",
            "777bf0ca9d599adc1d784a7340718434d1966ec16d261ca2c3bc598901e53426",
            "783e93f15c0a5aae9c916b366d40b7de10b4598102234e0b63e1b3098a03c574",
            "791194d4424534b0d1f451808596c1cdfbfba9dd3879f00b48ad27a3affeb266",
            "79625a65160c53c392a0eb06fe197af09245e7417c90601c3f2c5494d0b2be0c",
            "7aa57ee4fbcf18e25834dafa207c01951473f002719bc3a90841b734fd61faca",
            "7b52c7048352c3e8f792247ba9e4d9edd6e13c8d7f303d55622d65c78dc7d24b",
            "7f31c5d3aed53ec5946586a432e858601e53967398c7110f0c5742a1faad6f70",
            "7f31f7ca6a3dc6beb10f892e3b5bb9e687378dba043b6657e11d0ea0ef73f22f",
            "81f0698957f0d3968e098f35f4e3fcf2cb071e522a18b3fb59b40707324d6fba",
            "826ddb7884f81481c43aa9dde27b504ca6318d441290e0799b99d02530e8a0f7",
            "827192c16c0971ee7a09152d684fe5a654ccb3083cf8608c607083acb2bb7344",
            "831d8548ea317e0be1d54e524943e711002e3fc77df91f5474c93824561383e2",
            "844b4b774e621311414c2304b67aec8aa43a0706859af802677c438ebb487baa",
            "84f97e0086e098427e802869ad18a2c687e9026fd10e123049842cdd07d69ab6",
            "8632359d5e04f26b09c2741c92bbe069d1a697823c1b1bd8cf319e8651f2589c",
            "864159037f0434a1680c4bc6afb314620d7cec356ef0420859d9f710b6dfcd8d",
            "867f9f0874fd27aa350add492e291d430b667d2fa2f623f5782695fbd4b9cd65",
            "86d0d1405a9f0a6610a8ea6f5080df04b7300fa65d66b7b9152fec69679bf31a",
            "88c12c8f34695c33ec465b8eca40f5df249edbdb5921a98ec0cea54010ccb6e4",
            "8a5b070b5dae4003f00fd6195aa7f2dce370efc5fba835871ddaf81dcbdcecc9",
            "8ade9b6d35cbfb2fe6afa5b41538937eab69c526b42102d27e379042d1eb58d2",
            "8b65a33a00192a5bc712f4bae5387b62a2717d9b1cada6ee3563d1934a8150ed",
            "8c52633bf1540a42e43b756fafd235f79b2a4a80a6ce0b632f56b465962ac51e",
            "8cb0b27c18e9b815cbdd400acfe6f8a33a3863db592ade19a2cd9f55ccca6589",
            "8ed4849f18dd515bf136c0ba6da99427d1b9f371a681c0607836a284e0d71b18",
            "8f18f0261643254a7a17c9292bd4b86955be2757f736d31c2a96c582f2a154ff",
            "900ac1e64518f49eaa6f4e0e8c2e9a97b886fcc0048b0dad14a0dcc3354f6758",
            "9077b513c6a8fd39d9096e2bfa79013ae57d1e0c2a4b2210d122cd85d1570963",
            "9245b142df0bba432be9f6e52edef6c7f8afb45c70315684c8d1dd8803bd608e",
            "92a2399af729426604a48352eea59164c3071fe36ee97ea2dd0d0c0b50818f52",
            "93f7d82d3b9ab56f172354be1b32697d692a67d99450651d1f9d0d42308db9e4",
            "9418fe0f56a935965a703ba60d0eba9ce71abc77d77b30e52848eaea9e877abc",
            "95b484fb0335912179d4a179d10d531270d4aa50472cf624c6af17af689a9210",
            "95bfc20844edfdf1850f8c2685f791ed96ebf6dd11e1fcda6491e4aaeaa3126e",
            "95c390a61c0fb9d7a9ef08733169131e3533aeb30629cd82c544a17d590bc41f",
            "98bf20459bb356c98fc69443bd5e99e1d02e3fe232cc72240cb948269b01bd15",
            "9b076bd0937f43dabff9f009665ae68fdc324adb8d1d2c687348701f2a0fd3d3",
            "9c4ab418e6fe199fd1c796f7ddd84b1949483ea09fe54260a2d4cef24a0976bb",
            "9c89998cb512e5c9754e3dd993e131eb013ab7c7b6c233a9cc146f11839b3b4b",
            "9dffc8fd8dc541e09b1b79201e386f63a87d68ba5e0d57774d81cade5e36edb5",
            "a0783f30810ee5875462a69ee25dc44732a62b8d5a36f318b827c3744f24986c",
            "a1c7dc8a10d53ce4acdc10415a0e9b494b7b6f7ca140cb813f7ea7bebf93559d",
            "a24b2f699d6680e01f955321f9548a31bc4b6f273b1f0be0530152bcdde80952",
            "a37a202d33dd78495830e7acc265df62989e0796a42db3cd0aff7edb69c71cc0",
            "a3d459ed68507086b26e6a576e54edcd313ee0d2dba5e4b567c126bad0cebc64",
            "a59d4f8e6a159d18fde6a79276ac9b59440f717ac59349e754f1de9df3db884f",
            "a5c0efd69fe0d5a9786974c4678796eeadefe6e693bf417231cf741c752b8411",
            "a696689829f6d89b6f5e0191e8c0e1b6ebf721ebd78ae0d24d72ccf72908c76f",
            "a859cf5cd91b3121ac0850c74b3dad3a5cf436f3012825afe9e8c55dbded3dd5",
            "abc9327ca4346b434787140027d1d71f12170467a26104822e027bd156461715",
            "ace31ba6fa953817cc9532e3632ecba75a4c4dd9e473ded52f22e07a51409c4d",
            "ace539784d977209598c0583e3d38ce35f7f03e2d558729688fc151b2061ed72",
            "ae3e86e2683c236d11f340213017dcddc9b752a0b3bd962adae20f0540a0a6a2",
            "af7a92545207b98b4b17dbbf57191563de27d576a12163b0180b80a2c1507c31",
            "b2b09a42137206cffc6e544fdb366ebc09484249bc74a2dcfee73fe024596468",
            "b36817eb56e44a4ef602e733292bf5f67fc176b251c01ab3ddcc76c2a1463e6a",
            "b3a7d132c729e91d6837cbfc65dc33f35169d55cf6051247e09a74dafbc60005",
            "b442e0c9808a68180576f52cd5704a4b2e209efbf1637f4c5a4c70178ff4c155",
            "b467aa5a30b631e04d7ca6f3332fa39b007742d246ecaa690f2ba57e80216a91",
            "b78ebeb1942e00ca2ff2cb1fbcae34f44d153542a629861e79bbb264d57fc448",
            "b79fdfd0e9ddf2fabbda3f7ab8afeb50f2ce9e0135bcdafcdad46a2ad3a1858d",
            "b7a59c4b9384784a7a9d8e633fe7ce722a9b4744d04ec3ea7560be6bdcb3f441",
            "b7fb0078ea613edd992c6f16f50e09da52132386969e58114b1418cd99d7a949",
            "b9458b9c85638fd63883888c2e8b77c24f657aedc116f934adebd23def94cade",
            "ba8630c1baca5a2ad8101f3f2a9a93bf7c364416016e6e2ab7e2d2281c8a454f",
            "bbd3aeb10107c3c4614a9e73bc25e26f3871814fa30786ef9cfed06a2d1829ef",
            "bc69c9e714fc44c46cd7c892a543ffa17f7bf7a5a7ec4b946c60ff2bf143bf03",
            "bc967778c39431d693cfe02b475943b675e379f6797eb7a00a1d9123741e58d4",
            "bd5b7f3da2e04ff6ef6853e0a6e8aad1b689f8581e2a37480409017796ada0f6",
            "bf5bed3b011ccb917c11cc64a9097f2398280dfa4e950f110e30797c08e2d97b",
            "bfdaf8fb2de4d44f84d33a4ef61e0007ec6e090736a9d7525803d10c403fe760",
            "c002b06854430f7e56494b8cadfb32873992fc405a36956ed22a86f64f9bbd65",
            "c00b92c71d36d12b14007c603a0a9662627dd38c42e860288fda516a405053cd",
            "c0860311726ae6ef01469e693d69ebedf9f27e306c39bb635d0f856d118a986f",
            "c133944c756437f26d90ac6f045980d66b05e2356b239e0d92b80e169dcc1b44",
            "c14e1d05eb8a787d7c93b5c4c5e2a34624d7619b67a7c6c73ea0810077eeb229",
            "c237d76526ee2816aa4e9c0e84dfbd34cb60dc144025e16632c399276cf79834",
            "c2e2a09df4dbb78a0f37eebb1bf32f1cc67ea8a2d4e3ced81486e93496034a85",
            "c2f3e1cb321d8aefe3dc6d01190ef8225b3097bd9306a4c331cef223fb39cdb6",
            "c361dbb5b5ff1bdea4cafef7a4a69ab89c7a00bd4a15731a85086b158a0eb84e",
            "c51243e602021e23eee70751dd1d60f5f301d4e0109934ea6ca0831769a74198",
            "c53615889dc4c6386a2febc569d08eb66a270b881dd30b1efec70ba6f22f985c",
            "c5490b015e46c3235abf31d4d9854161d3d4d52fa05b8b4537d3874034875253",
            "c5976f32332737675561bacaa06c0494e15cd87e4f0f2296aabbb5e6068d5d6f",
            "c70367fd04d1e649b8898315154f450647a780af941f2485145155f6bc0cf547",
            "c7b213dd184662e68958f99e82b067b4a3e894b58b7eba2abcfb273366f1ffdb",
            "c97039ef89c396a74566fba53a8a7d09af6341015bb1fc873d7a78812600b7a1",
            "ca5a289191d7ebc3f1cb83421afe97a0187e33548b43d7e0d14de996614f1a87",
            "ca8385351dfcf4e876fe580fe01967853875130368a7d2b93e03f8fbc7ce23ea",
            "caed7faaace586978fd030b2763c7f4076211da21f93f56e66f9e565550c4ef1",
            "cc363a8c786110769d4956c443d84ec879643d83dbf681c26c686033140943d1",
            "ce7b45e47a2a416a38a503307abd52f4749b0879ca24453ef922862657c9b2f5",
            "d01fc90ee031f3fc19e1a071674410990ea90b50e67c26b338094793cc1bb2fd",
            "d0b285f8d36d9e4ec6845271261e59226f1da6b64b1941b1226f22c9794aa5c0",
            "d23e179b251b9bd225ffac1d0e0d8e2196f187433b38502db189121f4223676a",
            "d289345acfe8c92cd85c1e83c17b9202e03268bad8b3d4ff1c10093e995f2696",
            "d3d8fce8c94d5fffada901f4fb0270d93ada7fe99e7e2844d08a36e997a21c69",
            "d72d704eeca5a651dca42ae56d51fd2e674ddc1814b6eb57d3531cffd589e758",
            "d80d1a3e1c4f49c370a9df9a12af26de05444e1b36bd478ed75a2cfc91c651ee",
            "d817a4b6a4279e44bc22f19e5ea015b9551a3c0a0519d99f3b38e2e8a8053694",
            "d986668e4a159026980ec6e469fa1848a5c9eae6952ad4ec13d9eebe70213f15",
            "da09f277ea32f3ace30244c66a5cfa6763573aa0eca10271c5ae3031e3bffec4",
            "da9fc0c25fc27317ceada7af9722f9315f10eaf2da0dea1997908263ac09eed2",
            "dd806014b29278de7fa0a020aac28bb7fefdc7802bd2537505789f072d46704d",
            "de2d2c9d0c4a4183130a5ed2dad2d69a6fcef251a8b019e31aa26662e804c2b8",
            "df7c10bbb0e9fb9f19641972c83e02b65eb7ed7d61c1fdbd2857593e5351b7aa",
            "e1145b4a61261dd3783f0cbc395d21c9c09942771d235fbc9e23c92cb8532dba",
            "e17b353a16e7f97cf7e1d4b8181b0e888c7d49e3f335cb9278419fc34a9d83ff",
            "e984a2a11bf1414827cf97f9b188edb83c6c82d8a0aa3c46a093a3e3a26f42fa",
            "eacb026f4e1b60922bf0af968a55df3b81c6f5733818b290ff919abfe8d8ebf0",
            "ec8d5e48543daf81095f74e3cfb9030eaf8de8739af6dbe76d5d863510e86fd7",
            "ecea1476dc72cfed8b6e8fa373447fe2355d3943b14ed4fbe1bc4c2d0d7136d2",
            "ed2b827e4c50f454ea58a39f3db9efe789e1f5d3cc7a982fa1d1936d0ca2bd8b",
            "ed8dc03b53ea528830156730444e574a8e0ebf1bd746f46ac2690db3832cac75",
            "ee0cd2658bda580f636bff9334ba831d65a0e75308e21405c7381fbf69ea4995",
            "ee3648e108ebb859e41c01acfec10265a415f515539d87fc459b2de971b4b2b4",
            "eeedbd8d28c138601eef304d95f0bd4bdc0f64463ef8eeb78dfa99304a9d2b72",
            "eef6e6bc14aaa3902ee47765484d062a9add91c5190c5a5848f589dfaa86c189",
            "efa13595df371dcbc32d999dfb043730f2a191689d5ffab165c88adef2dd0d54",
            "f07139bc4ae78ed2c9cbd78344838539cdfadc0ee3e738c5ac1d25e3edbf456c",
            "f401d764b799d1f85ae7bc717842eef85bc7e6ad5e5c76e277c49178c6b8c141",
            "f4651a8a9d8d2248fbe1aae62da561f2be19986d24dfcad55dda534708aca433",
            "f514e85ae7ee7df1dab6e04f9d4f53a9913e1e06e5584a16eb72a913211873fe",
            "f5a06bd3da232d71521304a0bb5387a6da2cb88767bcc2fc50beb70ca4fd35d1",
            "f9b1a4da5ae0cb9e558453f68bdd63e38a7c1c1dd0e1c1c9380b969bd4ec5648",
            "fa65e60f9371480a0282e54fe9b57ef4f5693414c02984af8677d570e36168b6",
            "faf2f5c3414ba64b07fa862402520d286769309051045845d18386e415272aa7",
            "fb0d1b59aea475aaa870095425fdcc4dcdf0f6371e75da69e0b8f25bdc3922a6",
            "fbddc0e6ba1a920b125cc9961475ad70857540d37b9da9a1de012538b1cc0f94",
            "fdc359d172f7dc296d8b3ee3bdbfebdaf70331580745285191886738f9cca8ee",
            "fee8b8b78ec4a8c82115c28d90df2a76498519a1e7888559fe8a09f018ca2036",
            "ffa3a8f0aa0219f27aa5ac28184f225ac606b15f1e7f5ea4d69afb0f6d84781a",
        ]
    )
    assert len(deny) == 228
    scan = re.compile(
        r'/(?:home|media|mnt|tmp|Users|root|opt|var)/|[a-z]:[\\/]|https?[:][/][/]|(?:github[.]com|githubusercontent[.]com|gitlab[.]com|bitbucket[.]org)|git[@]|[\w.+-]+@[\w.-]+[.]\w+|(?:sk-|gh[pousr]_|github[_]pat_)[\w-]{10,}|AKIA[A-Z0-9]{16}|bearer\s+[\w.-]{8,}|-----BEGIN [A-Z ]*PRIVATE KEY|(?:api[_-]?key|access_token|password|authorization)\s*["\x27]?\s*[:=]|"(?:owner|repo|username|email|full_name|original_filename)"\s*:|(?:private|history_cache)/',
        re.I,
    )
    actual = {}
    tokens = set()
    for p in root.rglob("*"):
        assert not p.is_symlink()
        if p.is_dir():
            continue
        name = p.relative_to(root).as_posix()
        assert p.suffix in {".json", ".csv", ".py", ".md"}
        s = p.read_text(encoding="utf8")
        assert not scan.search(s), (name, scan.search(s))
        # All candidate ASCII identifiers, including compound names and punctuation boundaries.
        for word in re.findall("[a-z0-9_.-]+", (name + " " + s).lower()):
            tokens.add(word)
            parts = re.split("([^a-z0-9])", word)
            if 1 < len(parts) < 100:
                tokens.update(
                    "".join(parts[i:j])
                    for i in range(0, len(parts), 2)
                    for j in range(i + 1, len(parts) + 1, 2)
                )
        if p.suffix == ".json":
            d = json.loads(s)
            assert all(d[k] == v for k, v in locks.items())
        if p.suffix == ".md":
            assert all(k + " = " + str(v).lower() in s for k, v in locks.items())
        if p != Path(__file__).resolve():
            actual[name] = sha(p.read_bytes())
    assert actual == files and len(files) == 33
    assert not deny.intersection(sha(t.encode()) for t in tokens)
    print("Privacy: 34 files, 228 identifiers, 0 hits")


def tally(rows):
    ok = {a["task"] + a["layout"] + a["arm"]: a["New_K6"] == "True" for a in rows}
    assert len(ok) == len(rows) and all(
        k[:-1] + "H" in ok and k[:-1] + "U" in ok for k in ok
    )
    return dict(
        slots=len(ok),
        delivered=sum(bool(a["output_sha256"]) for a in rows),
        U=sum(v for k, v in ok.items() if k.endswith("U")),
        H=sum(v for k, v in ok.items() if k.endswith("H")),
        pairs=len(ok) // 2,
        PSR=sum(v and ok[k[:-1] + "H"] for k, v in ok.items() if k.endswith("U")),
        failures=dict(Counter(a["failure"] for a in rows if a["New_K6"] == "False")),
    )


def split(rows):
    return dict(
        total=tally(rows),
        **{
            k: {
                key: tally([a for a in rows if a[k] == key])
                for key in sorted({a[k] for a in rows})
            }
            for k in ("family", "layout", "kind")
        }
    )


def matched():
    A = {a["slot"]: a for a in table("T7A/*results")}
    B = {a["id"]: a for a in table("T7B/*results")}
    assert len(A) == 76 and A.keys() == B.keys()
    for i, a in A.items():
        b = B[i]
        assert all(
            a[k] == b[k]
            for k in [
                "task",
                "family",
                "layout",
                "arm",
                "source",
                "input_sha256",
                "prompt_sha256",
            ]
        )
        assert (
            a["contract_sha256"] == b["instruction_sha256"]
            and b["kind"] == "T2-" + a["kind"]
        )
        a["kind"] = b["kind"]
        assert (
            a["actual_model_id"] == "gemini-4-neon-high"
            and b["actual_model_status"] == "unverified"
            and b["configured_model"] == "gpt-6-luna"
        )
        for x in (a, b):
            assert len({x[k] for k in ("New_K4", "New_K6", "R_CF", "Dual_CF")}) == 1
            assert (x["New_K6"] == "True") == (x["failure"].lower() == "pass")
        assert (a["failure"] == "Environment") == (not a["output_sha256"]) and a[
            "outside"
        ] in ("", "0")
    assert Counter(x["status"] for x in A.values()) == dict(
        completed=23, infra_error=53
    )
    result = dict(**locks, model_calls=0)
    for group, keys, target in [
        ("full", sorted(A), [(13, 13, 13, 6, 7), (29, 36, 27, 14, 13)]),
        (
            "delivered_post_hoc",
            sorted(i for i, a in A.items() if a["output_sha256"]),
            [(13, 13, 13, 6, 7), (9, 13, 9, 0, 0)],
        ),
    ]:
        result[group] = {}
        for tag, src, t in zip(("T7A", "T7B"), (A, B), target):
            d = split([src[i] for i in keys])
            result[group][tag] = d
            assert tuple(d["total"][k] for k in ("U", "H", "PSR")) == t[:3]
            if group == "full":
                assert tuple(d["layout"][k]["PSR"] for k in ("B", "A*")) == t[3:]
    assert result["full"]["T7B"]["total"]["delivered"] == 76 and result["full"]["T7B"][
        "total"
    ]["failures"] == {"Model": 11}
    assert result["full"]["T7A"]["total"]["failures"] == {"Environment": 50}
    assert len(keys) == 26 and {A[k]["family"] for k in keys} == {
        "B4_007",
        "B4_015",
        "B4_020",
    }
    result["differences"] = [k for k in keys if A[k]["New_K6"] != B[k]["New_K6"]]
    assert result["differences"] == [
        "B4_015_B_Astar_U",
        "B4_015_B_B_U",
        "B4_015_C_Astar_U",
        "B4_020_A_B_U",
    ]
    for metric in ("New_K4", "New_K6", "R_CF", "Dual_CF"):
        for tag, summary in [
            ("T7A", data("T7A/*summary")["scores"][metric]["all"]["counts"]),
            ("T7B", data("T7B/*summary")["groups"]["all"][metric]),
        ]:
            assert all(
                summary[k] == result["full"][tag]["total"][k] for k in ("U", "H", "PSR")
            )
    assert sum(int(x["outside"]) for x in B.values() if x["arm"] == "H") == 2
    return result


def construction():
    f = table("P0B/t5")
    j = data("P0B/t5")
    assert len(f) == 84 and len({a["family"] for a in f}) == 28
    assert f == [{k: str(v) for k, v in x.items()} for x in j["rows"]]
    for a in f:
        x = Counter({k: int(v) for k, v in list(a.items())[3:]})
        for k, l, r in [
            ("formula", "translated", "isolated"),
            ("isolated", "same_shape", "distinct"),
            ("distinct", "no_variant", "nodes"),
            ("generated", "nodes", "extra_variants"),
            ("generated", "cap", "tried"),
        ]:
            assert x[k] == x[l] + x[r]
        assert x["tried"] == sum(list(x.values())[list(x).index("few_drivers") :])
    for kind, n in zip("ABC", [15, 19, 9]):
        rows = [a for a in f if a["kind"] == kind]
        assert len(rows) == 28 and all(
            sum(int(a[k]) for a in rows) == v for k, v in j["totals"][kind].items()
        )
        assert [
            sum(int(a[k]) for a in rows) for k in ("formula", "distinct", "accepted")
        ] == [23494, 1436, n]
    assert len({a["family"] for a in f if int(a["accepted"])}) == 21 and [
        sum(int(a[k]) for a in f) for k in ("generated", "tried")
    ] == [941, 72]
    assert not data("P0B/b6_isolation")["violations"]
    slots = data("P0B/b6_summary")["slots"]
    assert len(slots) == 204
    for a in table("P0B/b6_tier"):
        if a["solver"] != "B6":
            if (
                a["tier"] == "2"
                and a["source"] == "GitHub"
                and a["solver"] in ["B4", "B5"]
            ):
                assert a["PSR"] == "0" and a["n"] == "19"
            continue
        s = [
            x
            for x in slots
            if str(x["tier"]) == a["tier"]
            and x["layout"] == a["layout"]
            and a["source"] in ["All", x["source"]]
        ]
        u, h = [{x["task"] for x in s if x["arm"] == k and x["passed"]} for k in "UH"]
        assert [
            len(s) // 2,
            len(u),
            len(h),
            sum(x["changed"] for x in s if x["arm"] == "H"),
            len(u & h),
        ] == [int(a[k]) for k in ("n", "U", "H", "H_edits", "PSR")]
    m = data("P0B/m2")
    g = m["rows"]
    assert len(g["dev"]) == len(g["unseen"]) == 160
    g["without_B4_029"] = [x for x in g["unseen"] if x["family"] != "B4_029"]

    def valid(x):
        return str(x["valid_task"]) == "True"

    joint = Counter(
        (x["family"], x["seed"])
        for x in g["unseen"]
        if x["method"] in ["M2+", "M3"] and valid(x)
    )
    g["both_valid"] = [x for x in g["unseen"] if joint[x["family"], x["seed"]] == 2]
    for a in table("P0B/m2"):
        s = [x for x in g[a["group"]] if x["method"] == a["method"]]
        assert (len(s), sum(map(valid, s))) == (int(a["n"]), int(a["valid"])), a
        assert math.isclose(sum(map(valid, s)) / len(s), float(a["rate"]))
        assert sum(x["failure_reason"] == "timeout" for x in s) == int(a["timeouts"])
        for key in ("lo_recalc_calls", "elapsed_s"):
            assert math.isclose(
                sum(float(x[key]) for x in s), float(a[key + "_total"]), abs_tol=1e-5
            )
    diag = m["diagnostic_only"]
    assert (
        diag["budget"] == 600
        and diag["samples"]["row_heading"] == 294
        and sum(diag["samples"].values()) == 300
    )
    print("P0B: 84 funnel rows, 204 B6 slots, 320 frozen runs")


def layout():
    j = data("P0C/bcrop")
    t = j["triplets"]
    r = table("P0C/bcrop_c")
    assert len(t) == 31 and len(r) == 93 and j["slots"] == 315
    missed = []
    for a in t:
        assert not any(a["scenario_max_abs_errors"] + a["k6_max_abs_errors"])
        rows = {x["layout"]: x for x in r if x["task"] == a["task"]}
        assert len(rows) == 3
        match = all(
            abs(int(rows["B_crop"][k]) - int(rows["A*"][k]))
            <= 0.1 * max(1, int(rows["A*"][k]))
            for k in ["formulas", "candidates"]
        )
        assert match == a["matched"]
        if not match:
            missed.append(a["task"])
    assert set(missed) == set("dev_01 B4_022 G015_B G015_C B5_003_B B5_003_C".split())
    rows = table("P0C/bcrop_b")
    assert len(rows) == 2682
    by = {
        (x["task"], x["layout"], x["solver"], x["seed"], x["state"]): int(x["passed"])
        for x in rows
    }
    assert len(by) == 2682
    for (task, l, s, seed, state), v in by.items():
        if state == "K":
            assert v == by[task, l, s, seed, "U"]
    for g in j["baseline_means"]:
        sub = [
            a for a in rows if all(a[k] == g[k] for k in ("cohort", "layout", "solver"))
        ]
        for arm in "KUH":
            scores = [int(a["passed"]) for a in sub if a["state"] == arm]
            assert math.isclose(sum(scores) / len(scores), g[arm])
        pairs = [
            int(a["passed"]) * by[a["task"], a["layout"], a["solver"], a["seed"], "H"]
            for a in sub
            if a["state"] == "U"
        ]
        assert math.isclose(sum(pairs) / len(pairs), g["PSR"])
        assert g["L"] == g["search"] == g["structure"] == 0
    for l in ("B", "B_crop", "A*"):
        for cohort, solvers, n, target in [
            ("strict", ["B2", "B3"], 8, 4 if l == "B" else 8),
            ("T5", ["B3", "B4", "B5"], 19, 0),
        ]:
            for s in solvers:
                z = [
                    int(a["passed"])
                    for a in rows
                    if (a["layout"], a["cohort"], a["solver"], a["state"])
                    == (l, cohort, s, "U")
                ]
                assert (len(z), sum(z)) == (n, target)
    j = data("P0C/t4")
    o = j["outer"]
    b = o["text"].encode()
    assert len(b) == 73 and sha(b) == o["gemini_sha256"] == o["openai_sha256"]
    z = {
        (a["family"], a["system"], a["layout"], a["state"]): a["category"]
        for a in j["slots"]
    }
    assert len(z) == 128
    for l, want, p in [("B", 3, 0.0625), ("Astar", 5, 0.25), ("all", 2, 0.03125)]:
        pairs = {
            f: [
                int(
                    all(
                        z[f, m, ll, s] == "pass"
                        for ll in (["B", "Astar"] if l == "all" else [l])
                        for s in ("CKUH" if l == "all" else "UH")
                    )
                )
                for m in ["gemini", "openai"]
            ]
            for f in {k[0] for k in z}
        }
        c = Counter(tuple(x) for x in pairs.values())
        n = c[1, 0] + c[0, 1]
        exact = min(
            1, 2 * sum(math.comb(n, i) for i in range(min(c[1, 0], c[0, 1]) + 1)) / 2**n
        )
        assert (
            exact == p == j["tests"][l]["p"]
            and pairs == j["tests"][l]["family_pairs_gemini_first"]
        )
        assert list(map(sum, zip(*pairs.values()))) == [8, want]
    for m, expected in [
        ("gemini", dict(pass_count=16)),
        ("openai", dict(pass_count=8, healthy_edit=2, missing=3)),
    ]:
        outcomes = Counter(
            z[f, m, l, "H"]
            for (f, model, l, state), v in z.items()
            if model == m and state == "U" and v == "pass"
        )
        outcomes["pass_count"] = outcomes.pop("pass")
        assert outcomes == expected
    print("P0C: 31 triplets, 2682 baselines, 128 T4 slots, exact paired tests")


def grading():
    manifest = data("P0D/frozen")
    j = data("P0D/ablation")
    safe = data("P0D2/domain_safe_su")
    code = path("P0D/strategies.py").read_bytes()
    assert (
        set(manifest["sha256"].values()) == {sha(code)}
        and manifest["frozen_ns"] < j["generated_ns"]
    )
    tree = ast.parse(code)
    assert not any(
        isinstance(n, ast.ImportFrom)
        or isinstance(n, ast.Import)
        and any(a.name not in ("random", "math") for a in n.names)
        or isinstance(n, ast.Name)
        and n.id in ["open", "eval", "exec", "__import__"]
        for n in ast.walk(tree)
    )
    rows = table("P0D/ablation")
    assert len(rows) == 3840 and len(j["groups"]) == 20
    far = {}
    for g in j["groups"]:
        k = g["K"]
        s = g["strategy"]
        batch = [x for x in rows if x["strategy"] == s and int(x["K"]) == k]
        assert len(batch) == 192 and {int(a["id"]) for a in batch} == set(range(192))
        assert sum(x["bad"] == "True" for x in batch) == 96
        errors = []
        for a in batch:
            accepted = a["accepted"] == "True"
            assert a["stopped"] == "False" and accepted == (not a["first_hit"])
            if a["bad"] == "False":
                assert accepted
            elif accepted:
                errors.append(int(a["id"]))
            if s.startswith("S5"):
                hit = safe["blind_first_hits"][a["id"]]
                assert a["first_hit"] == ("" if hit is None or hit > k else str(hit))
        assert (
            sorted(errors) == sorted(g["miss_ids"])
            and g["FAR"] == len(errors) / 96
            and g["FRR"] == 0
        )
        far.setdefault(s[:2], {})[k] = len(errors)
        if s.startswith("S5"):
            b = safe["blind"][str(k)]
            assert b["differences"] == b["stopped"] == b["false_rejects"] == 0 and b[
                "false_accepts"
            ] == len(errors)
    assert [[far["S" + str(i)][k] for k in (4, 6, 12, 24)] for i in range(1, 6)] == [
        [34, 25, 19, 9],
        [95, 94, 94, 94],
        [95, 94, 94, 94],
        [87, 77, 64, 39],
        [36, 23, 6, 3],
    ]

    def index(d):
        return {(a["group"], a["slot"]): a for a in d["rows"]}

    old = index(data("P0D/real"))
    new = index(data("P0D2/domain_safe_se"))
    assert len(old) == 144 and old.keys() == new.keys()
    for key, a in old.items():
        b = new[key]
        assert a["lock"] == b["lock"] and not (a["stop6"] or b["stop6"] or b["stop24"])
        assert (
            a["K6"]
            == a["historical_main"]
            == a["historical_K6"]
            == b["K6"]
            == b["K24"]
            == b["historical_main"]
            == b["historical_K6"]
        )
        assert a["stop24"] == b["old_stop24"] == (a["K24"] is None)
        if a["stop24"]:
            assert a["invalid_gold"] == b["skipped"] == [24] and b["selected"] == list(
                range(1, 24)
            ) + [25]
        else:
            assert a["K24"] == b["K24"]
    for group, g in safe["history"].items():
        sub = [
            a
            for a in new.values()
            if group == "all"
            or a["group"] == group
            or (group == "previously_stopped" and a["old_stop24"])
        ]
        assert len(sub) == g["slots"] and sum(a["missing"] for a in sub) == g["missing"]
        assert sum(a["old_stop24"] for a in sub) == g["old_stop24"]
        for k in ("K6", "K24"):
            assert sum(a[k] for a in sub) == g[k]["passed"]
    assert sum(a["K24"] for a in new.values()) == 128
    assert Counter(a["K24"] for a in new.values() if a["old_stop24"]) == {
        True: 59,
        False: 1,
    }
    print(
        "P0D/D2: 3840 decisions, 768 blind comparisons, 144 historical slots, stops 60 -> 0, flips 0"
    )


def offline():
    t = data("P0A2/primary")["targets"]
    s = data("P0A2/frozen")["slots"]
    assert len(t) == 8 and Counter(x["kind"] for x in t) == {"T2-A": 3, "T2-B": 5}
    assert all(x["task"] == min(x["candidates"]) for x in t)
    assert len(s) == 32 and {(a["task"], a["layout"], a["state"]) for a in s} == {
        (x["task"], l, k) for x in t for l in ["B", "A*"] for k in "CK"
    }
    assert all(
        a["approved"] is False
        and (
            a["state"] == "K"
            or a["checks"] == dict(blank="FAIL", constant="FAIL", gold="PASS")
        )
        for a in s
    )
    print("P0A2: 32 unapproved slots, 16 C controls checked")


if __name__ == "__main__":
    privacy()
    assert matched() == data("t7_matched")
    print("T7A/B: 76 + 76 slots, 26 jointly delivered, 4 differences")
    construction()
    layout()
    grading()
    offline()
