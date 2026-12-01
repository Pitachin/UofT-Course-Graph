"""Manual reading notes for a purposive, stratified check of the inherited parser."""
# These are source-specific adjudications. The audit verifies the final decisions against the
# original clause text and ties every review to its exact saved wording.
REVIEWS = {
    "EST200H1": ("nested_and_or", "agree", "EST100H1 and EST101H1 form one joint route. Instructor permission is a separate route."),
    "MAT475H1": ("nested_and_or", "agree", "Choose one linear algebra route and one calculus route, plus the upper-level credit. MAT235H1 and MAT236H1 are paired."),
    "PCL477H1": ("nested_and_or", "agree", "A chemistry route from the list and 9.0 credits are required. The paired UTM and paired UTSC courses remain conjunctions."),
    "BCH311H1": ("nested_and_or", "corrected", "The bracketed UTSC label applies to the two-course alternative. BIOC13H3 is a real alternative member; the original AST left it unresolved."),
    "MAT347Y1": ("grade", "partial", "MAT257Y1 is a route. The 85% qualifier precedes the paired alternatives MAT247H1/MAT247H5. The AST assigned it only to the first; membership is clear, exact scope must not be silently narrowed."),
    "CHM237H1": ("grade", "corrected", "CHM236H1 is required with minimum 63%. The old AST left the clause unparsed."),
    "CSC111H1": ("grade", "agree", "CSC110Y1 is required, minimum 70%."),
    "STA357H1": ("grade", "corrected", "A statistics and a mathematics route are required. The MAT235H1+MAT236H1 route uses the average of the two marks, 80%, rather than a separate threshold for each. The old AST left this route unresolved."),
    "CRI322H1": ("credit_pool", "corrected", "The required 1.0 credit can be met by any two of three half courses. The old inner ALL does not mean all three."),
    "NMC473H1": ("credit_pool", "corrected", "Choose enough of the listed courses for 1.0 credit. Either full course alone works, so NMC278H1 contributes only as part of a broader study plan and can never be indispensable."),
    "HPS444H1": ("credit_pool", "corrected", "The list requires 1.0 credit including at least 0.5 at 300+ level. HIS313H1 is in the pool. Contacting the unit is not an automatic waiver."),
    "BCH473Y1": ("cohort", "corrected", "Specialist and Major have separate prior-work lists. The original AST mixed the student cohorts and missed some leaves."),
    "ANA411H1": ("cohort", "agree", "The KPE branch requires three courses. The A&S branch is ANA300Y1 at 78% or equivalent. The text identifies these cohorts without publishing a general route."),
    "CSC486H1": ("cohort", "agree", "General and Faculty of Applied Science and Engineering students have separate routes. There is no common named course."),
    "PHL473H1": ("cohort", "corrected", "PHL210Y1 and approval from both the instructor and Department are jointly required."),
    "CSC384H1": ("substitution", "agree", "The named program and 9.0 credits condition two substitutions. The nested alternatives replace CSC263H1 only under that condition, and STA220H1 or PSY201H1 replace STA237H1. Engineering has a separate study path."),
    "BCH210H1": ("substitution", "corrected", "The first route pairs CHM135H1 with CHM136H1, or accepts CHM151Y1. Text describing exclusions supplies a separate equivalency rule, plus explicit UTM and UTSC paired routes and a passing-grade requirement for deferred marks."),
    "ECO475H1": ("negation", "corrected", "Choose ECO375H1 (70%) or ECO374H1 (80%). The note explicitly rejects STA302H1."),
    "CSC311H1": ("cohort", "partial", "The two cohorts and course alternatives are identifiable. Some mark qualifiers before slash or paired courses have ambiguous scope. Keep named options by cohort and withhold any universal or precisely scoped grade claim."),
    "HIS394H1": ("permission", "agree", "Any one listed course, or instructor permission. HIS481H1 appears in the first set of alternatives."),
    "HIS481H1": ("credit_pool", "corrected", "14.0 credits and 1.0 from the closed History list. Digits following HIS322H1, HIS342H1 and HIS352H1 are separate from the official linked course codes. HIS394H1 is a pool member."),
}

# Manual membership is used only where the independent grammar cannot certify the source.
# Membership-limited decisions retain the reading note and make no claim about mandatory edges.
APPROVED = {
    "BCH311H1": {"alternative":"BCH210H1 BIOC12H3 BIOC13H3"},
    "MAT347Y1": {"alternative":"MAT257Y1 MAT247H1 MAT247H5"},
    "STA357H1": {"alternative":"STA257H1 STA237H1 MAT257Y1 MAT237Y1 MAT235Y1 MAT235H1 MAT236H1"},
    "HPS444H1": {"credit_pool_member":"HPS205H1 HPS240H1 HPS245H1 HPS260H1 HPS301H1 HPS304H1 HPS316H1 HPS318H1 HPS319H1 HPS331H1 HPS351H1 HPS354H1 HPS402H1 HPS430H1 HPS431H1 HPS442H1 HIS218H1 HIS313H1"},
    "CSC384H1": {
        "conditional":"CSC263H1 CSC265H1 CSC263H5 CSCB63H3 STA237H1 STA247H1 STA255H1 STA257H1 STAB57H3 STAB52H3 ECE345H1 ECE358H1 MIE245H1 ECE302H1 STA286H1 CHE223H1 CME263H1 MIE231H1 MIE236H1 MSE238H1 ECE286H1",
        "conditional_substitution":"CSC111H1 CSC148H1 CSC165H1 MAT148H1 MAT149H1 MAT137Y1 STA220H1 PSY201H1"
    },
    "BCH210H1": {"alternative":"CHM135H1 CHM136H1 CHM151Y1","conditional":"CHM110H5 CHM242H5 CHMA11H3 CHMB41H3"},
    "ECO475H1": {"alternative":"ECO375H1 ECO374H1"},
    "CSC311H1": {"conditional":"CSC207H1 CSC207H5 CSCB07H3 MAT235H1 MAT235Y1 MAT237Y1 MAT257Y1 MAT130H1 MAT135H1 MAT136H1 MAT148H1 MAT158H1 MAT149H1 MAT159H1 MAT137Y1 MAT157Y1 MAT223H1 MAT240H1 STA237H1 STA247H1 STA255H1 STA257H1 APS105H1 APS106H1 ESC180H1 CSC180H1 MAT291H1 MAT294H1 MIE230H1 MAT186H1 MAT187H1 MAT194H1 MAT195H1 ESC194H1 ESC195H1 MAT185H1 MAT188H1 STA286H1 CHE223H1 CME263H1 MIE231H1 MIE236H1 MSE238H1 ECE286H1"},
    "HIS481H1": {"credit_pool_member":"HIS319H1 AFR370H1 HIS322H1 HIS342H1 HIS352H1 HIS383Y1 HIS394H1"},
}


REVIEWED_TEXT_SHA256 = {
    "EST200H1": "87f4293d9f137ba045b5fffc54859ab3c34e80e8a5123388a46114ecc06ad4de",
    "MAT475H1": "f87b6ed7450b14bc66661e497fbfa7863a6ce87c6398e30a54fc016efcccf8e4",
    "PCL477H1": "c5e29018d4603e8ab1a2d87a5ed01c9dec8aa1f0786041d74fbd23013c7b41b5",
    "BCH311H1": "178a483522a23522025b586ecd8e9d56039b383650703f819f91627282f7bd5d",
    "MAT347Y1": "a4619914a02dcb1ce50ff8b0852835b737c31958c41e24dbb47c43b68c26f7be",
    "CHM237H1": "6776ff38966074af13d3118fe7dbd1599396f69c10d4067fafb957297746b8d4",
    "CSC111H1": "c4832b2e51ac4a7c8b15766163492ad2b73a0e9a7a1fc706023202942fb890a2",
    "STA357H1": "e9836b2bcfcdcd59069bd18c219596f6929f251cc6fc0f5e582d5446b9b794eb",
    "CRI322H1": "44092a93fdf382b3d8e44c422d13a6335578c6257df7e29448729566ebd430a0",
    "NMC473H1": "15455bbfbfe8ca6b29427f6e1011c0a4f223791aea95f972ca1f3c73d87b51c6",
    "HPS444H1": "c57ef3c59901aa54be18d9045da3c0927852aee92b5ef5c29e770ce489e06085",
    "BCH473Y1": "d47a6c5f9580b663069bf8ac18620d841826403ff4c8d6f1bc1fadca9fc86a6a",
    "ANA411H1": "8b133e8c389f9dd3e4aeb478453fba432c2361027768cf338c0f16e7c837c3f8",
    "CSC486H1": "5b93e3c4fdb9029a0851b7631a46eb52229ccfef08b927f74d53a7e902b6bcfc",
    "PHL473H1": "9a8d4d77f6f00d29030e62501d196f7575ec35100140dc17c5df25890e0c0a7d",
    "CSC384H1": "c5ccd0aeb7624a0a4b1ea708e7fd4303e7c8c13416d76f7f10ec4b78d25720a9",
    "BCH210H1": "7a0bf7ea4aed20c7135cf037354c6f41462140b7d8c89605465be87cc5441f6b",
    "ECO475H1": "035bcf2448ab0ba81fc849fbdce6ee5aa8d3566ede0947b217256dfbc4273807",
    "CSC311H1": "ac9ba2ef7b9e07312fcae47fe05445df55aaa810615efe51ae2bfa1c59e8d567",
    "HIS394H1": "4ef79d9d502e4578fc22ed005f82c71073e5078f019bf4972acff6feeb1b0cb8",
    "HIS481H1": "854b729b8037ef4d049547eba6d6f55c1af7b2ab17aec2a4e2542035dc8369b1",
}
