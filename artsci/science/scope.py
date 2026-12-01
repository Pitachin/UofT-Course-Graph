"""Define science coverage from official area, course series and documented content."""
import re

# The centre of gravity of each core series is attested by these programme-area listings.
# Research, topics and fieldwork in those series inherit their disciplinary scope unless
# the description specifically establishes a chiefly non-scientific objective.
CORE = {
    "ACT":("formal","Actuarial Science"), "APM":("formal","Mathematics"),
    "CSC":("formal","Computer Science"), "MAT":("formal","Mathematics"),
    "STA":("formal","Statistical Sciences"), "AST":("physical","Astronomy and Astrophysics"),
    "CTA":("physical","Canadian Institute for Theoretical Astrophysics"),
    "CHM":("physical","Chemistry"), "MSE":("physical","Materials Science"),
    "PHY":("physical","Physics"), "PLN":("physical","Planetary Science"),
    "ESS":("earth_environment","Earth Sciences"),
    "ANA":("life","Anatomy"), "BCB":("life","Cell and Systems Biology"),
    "BCH":("life","Biochemistry"), "BIO":("life","Biology"), "CSB":("life","Cell and Systems Biology"),
    "EEB":("life","Ecology and Evolutionary Biology"), "HMB":("life","Human Biology"),
    "IMM":("life","Immunology"), "LMP":("life","Laboratory Medicine and Pathobiology"),
    "MGY":("life","Molecular Genetics and Microbiology"), "NFS":("life","Nutritional Sciences"),
    "PCL":("life","Pharmacology and Toxicology"), "PHC":("life","Chemistry"), "PSL":("life","Physiology"),
}

# Cross-listed or interdisciplinary courses were read at the course level. These choices
# apply to this study's operational boundary, rather than any official science designation.
INCLUSIONS = (
    ("behavioural","Empirical psychology, cognition, neuroscience or supervised experimental research",
     """PSY100H1 PSY195H1 PSY197H1 PSY198H1 PSY199H1 PSY203H1 PSY210H1 PSY240H1 PSY260H1 PSY270H1 PSY280H1 PSY290H1
        PSY304Y1 PSY309H1 PSY312H1 PSY313H1 PSY316H1 PSY319H1 PSY329H1 PSY330H1 PSY333H1 PSY339H1 PSY341H1 PSY342H1
        PSY349H1 PSY359H1 PSY360H1 PSY362H1 PSY369H1 PSY370H1 PSY371H1 PSY372H1 PSY378H1 PSY379H1 PSY380H1 PSY389H1
        PSY390H1 PSY396H1 PSY397H1 PSY400Y1 PSY410H1 PSY417H1 PSY440H1 PSY460H1 PSY470H1 PSY471H1 PSY473H1
        PSY475H1 PSY480H1 PSY490H1 PSY492H1 PSY493H1 PSY494H1 PSY495H1 PSY496H1 PSY497H1
        COG100H1 COG200H1 COG250Y1 COG341H1 COG342H1 COG344H1 COG403H1
        BPM432H1 JHA410H1 JLS473H1 LIN228H1 LIN323H1 LIN423H1 FRE376H1"""),
    ("formal","Formal, statistical or computational methods are taught as core subject matter",
     """PSY201H1 PSY202H1 PSY305H1 PSY474H1 COG260H1 GGR270H1 GGR274H1
        GGR172H1 GGR272H1 GGR273H1 GGR372H1 GGR373H1 GGR375H1 GGR376H1 GGR377H1 GGR386H1 GGR462H1 GGR472H1 GGR473H1
        JCC250H1 JSC270H1 JSC370H1 JSC470H1 LIN305H1 LIN405H1 JFL484H1
        FRE383H1 FRE483H1 SPA424H1 NMC268H1 NMC459H1 ENG286H1 IRW220H1
        ECO220Y1 ECO225H1 ECO227Y1 ECO372H1 ECO374H1 ECO375H1 ECO462H1 ECO475H1 ECO482H1 ECO489H1
        POL222H1 POL232H1 SOC202H1 SOC252H1 RSM338H1 RSM371H1 RSM384H1 RSM470H1
        PHL245H1 PHL246H1 PHL345H1 PHL347H1 PHS250H1 ABP107Y1 ARH312Y1"""),
    ("earth_environment","Physical environment, climate, conservation, energy systems, or scientific field methods",
     """ENV101H1 ENV194H1 ENV200H1 ENV237H1 ENV238H1 ENV262H1 ENV316H1 ENV336H1 ENV338H1 ENV346H1
        ENV395Y0 ENV396H0 ENV396Y0 ENV431H1 ENV432H1 ENV452H1
        GGR203H1 GGR314H1 GGR315H1 GGR347H1 GGR348H1 GGR388H1 GGR390H1 GGR415H1
        JEG100H1 JEG201H1 JEG205H1 JEG206H1 JEG301H1 JEG305H1 JEG308H1 JEG406H1
        JGA305H1 JGE481H1 JPE395H1 JPE493H1 INS242H1 ARH306Y1
        FOR200H1 FOR201H1 FOR301H0 FOR301H1 FOR305H1 FOR306H1 FOR307H1 FOR310H1
        FOR401H1 FOR403H1 FOR404H1 FOR413H1 FOR417H1 FOR418H1 FOR419H1"""),
    ("physical","Physical or chemical processes, materials, or scientific measurement",
     """ABP108Y1 FOR300H1 FOR410H1 FOR420H1 FOR423H1 FOR426H1"""),
    ("life","Biological, biomedical, epidemiological or bioarchaeological mechanisms or methods",
     """ENV341H1 ENV441H1 PHS300H1 PHS373H1 CJH332H1 EHJ352H1 JEH455H1 JPM300H1 JPM400Y1 MIJ485H1
        ANT203Y1 ANT208H1 ANT333Y1 ANT334Y1 ANT335Y1 ANT336H1 ANT338H1 ANT339H1 ANT415Y1 ANT430H1 ANT433H1
        ANT436H1 ANT438H1 ANT481H1"""),
)

EXCEPTIONS = {
    "ACT390H1":"Career preparation, networking and professional workshops dominate the published description.",
    "NFS482H1":"Operational management, regulatory compliance and food-service workflows dominate the description.",
    "ACT391H1":"General professional internship; the catalogue does not specify a scientific project.",
    "CSB199H1":"Biotechnology is the setting; the central questions are socially responsible application and discussion.",
    "CSC300H1":"Catalogue describes computing ethics, privacy and governance as the principal content.",
    "CSC454H1":"Catalogue describes startup development and commercialization as the principal content.",
    "HMB306H1":"Focuses on moral consequences and bioethics of emerging technologies.",
    "HMB406H1":"Ethical cases in research and clinical practice are central.",
    "MAT390H1":"Catalogue explicitly emphasizes historical issues.",
    "PCL389H1":"Community-service learning on social, health and political aspects of drugs.",
    "PHC470H1":"Critical analysis of domestic and global pharmaceutical policy.",
    "COG345H1":"Moral, social and political questions raised by cognitive-science research.",
    "COG415H1":"The field placement is not tied to an experimental or computational project in the catalogue.",
    "ENV320H1":"National policy is the principal subject.",
    "ENV422H1":"Environmental law is the principal subject.",
    "GGR332H1":"Social geography of climate change, rather than physical climate science.",
    "GGR416H1":"Environmental impact assessment is covered primarily as a planning tool.",
    "PSY220H1":"Survey of social perception, attitudes and groups; dedicated scientific-method labs are evaluated separately.",
    "PSY395H1":"Neuroethics rather than neuroscience mechanisms or methods.",
    "PSY422H1":"Community psychology and advocacy.",
    "JPH311H1":"History and intellectual context of theories rather than training in physical methods.",
    "JPH441H1":"Ethical and philosophical practices of science and research.",
    "JCA302H1":"Religion and cosmology from a historical/interdisciplinary perspective without core physical-science methods.",
    "JSC301H1":"Pedagogy and public outreach, rather than science concepts or scientific measurement.",
    "JAH350H1":"The catalogue explicitly frames outbreaks through a social-science lens.",
    "NMC349H1":"Climate is used to interpret historical events rather than taught as physical climate science.",
}

VARIABLE = re.compile(r"special topics|research opportunity|directed reading|independent (?:study|studies|research)|"
                      r"research excursions|practicum|placement|individual (?:study|projects)|professional experience",re.I)

def review_map():
    """Build a one-to-one index of individually reviewed inclusions."""
    result = {}
    for family,reason,group in INCLUSIONS:
        for code in group.split():
            if code in result:
                raise ValueError(f"Repeated manual inclusion {code}")
            result[code]=(family,reason)
    return result


def classify(row, description, approved):
    """Return the course-level inclusion decision and affirmative or negative rationale."""
    code,subject = row["code"],row["subject_code"]
    official = {u["area"] for u in row["academic_units"]}
    if code in EXCEPTIONS:
        return False,"","content_exclusion",EXCEPTIONS[code]
    if code in approved:
        family,basis = approved[code]
        if not description:
            raise ValueError(f"Individual inclusion lacks description: {code}")
        return True,family,"individual_content_review",basis
    if subject in CORE:
        family,expected = CORE[subject]
        if expected in official and description:
            return True,family,"science_area_and_course_series",f"{expected} area and {subject} series; course content or domain-bounded study in the saved description"
        return False,"","core_evidence_unconfirmed","Expected programme area or description was not documented"
    if not description:
        return False,"","description_unavailable","The saved listing lacks a description; science content is unconfirmed"
    if VARIABLE.search(row["title"]):
        return False,"","variable_topic","Catalogue does not establish a science-bounded topic, lab or project for this course"
    return False,"","outside_science_content","Official area and available course content do not establish a substantial science or formal-methods objective for this study"

