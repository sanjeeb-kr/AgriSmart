"""
scripts/04_import_schemes.py
Seeds 14 well-known central government agriculture schemes.
Includes official links, category, eligibility, and leave last_verified empty for student verification.
"""
import hashlib
from app.database import SessionLocal, engine, Base
from app.models import Scheme

SCHEMES_DATA = [
    {
        "name": "PM-KISAN (Pradhan Mantri Kisan Samman Nidhi)",
        "category": "Direct Income Support",
        "description": "Provides financial assistance of Rs. 6,000 per year in three equal 4-monthly installments of Rs. 2,000 directly into the bank accounts of all landholding farmer families across India.",
        "eligibility": "All landholding farmer families with cultivable landholding in their names. Institutional landholders and high income-tax payers are excluded.",
        "benefits": "Rs. 6,000 per year transferred directly via DBT into Aadhaar-linked bank accounts.",
        "how_to_apply": "Register online on PM-KISAN portal (pmkisan.gov.in) with Aadhaar, Land ownership document, and bank account details, or visit nearest CSC center.",
        "official_url": "https://pmkisan.gov.in",
        "applicable_states": "All",
        "min_land_acres": 0.0,
        "max_land_acres": 9999.0
    },
    {
        "name": "PMFBY (Pradhan Mantri Fasal Bima Yojana)",
        "category": "Crop Insurance",
        "description": "Comprehensive risk insurance covering yield losses due to non-preventable natural risks from pre-sowing to post-harvest stages.",
        "eligibility": "All farmers growing notified crops in notified areas including sharecroppers and tenant farmers.",
        "benefits": "Maximum premium payable by farmers is only 2% for Kharif food/oilseeds, 1.5% for Rabi crops, and 5% for annual commercial/horticultural crops. Balance premium paid by Govt.",
        "how_to_apply": "Apply through bank branches, Primary Agricultural Credit Societies (PACS), or National Crop Insurance Portal (pmfby.gov.in).",
        "official_url": "https://pmfby.gov.in",
        "applicable_states": "All",
        "min_land_acres": 0.0,
        "max_land_acres": 9999.0
    },
    {
        "name": "Soil Health Card Scheme",
        "category": "Soil & Nutrients",
        "description": "Issues soil health cards to farmers every 2 years carrying nutrient status (N, P, K, micro-nutrients) and customized fertilizer recommendations.",
        "eligibility": "All farmers with agricultural land across all states and union territories.",
        "benefits": "Free soil testing and scientific dosage guidelines to reduce excess fertilizer expenses and boost soil fertility.",
        "how_to_apply": "Contact local agriculture extension officer or visit nearest Krishi Vigyan Kendra (KVK) for soil sample collection.",
        "official_url": "https://soilhealth.dac.gov.in",
        "applicable_states": "All",
        "min_land_acres": 0.0,
        "max_land_acres": 9999.0
    },
    {
        "name": "PMKSY (Pradhan Mantri Krishi Sinchayee Yojana) - Per Drop More Crop",
        "category": "Irrigation",
        "description": "Focuses on micro-irrigation systems (Drip and Sprinkler) to enhance water use efficiency at farm level and precision water management.",
        "eligibility": "All farmers, self-help groups, and cooperatives with land having access to an assured water source.",
        "benefits": "Subsidy up to 55% for small/marginal farmers and up to 45% for other farmers on micro-irrigation equipment installation.",
        "how_to_apply": "Apply online via State Department of Horticulture / Agriculture portals or through registered micro-irrigation system suppliers.",
        "official_url": "https://pmksy.gov.in",
        "applicable_states": "All",
        "min_land_acres": 0.1,
        "max_land_acres": 12.5
    },
    {
        "name": "Kisan Credit Card (KCC)",
        "category": "Credit & Loans",
        "description": "Provides timely and hassle-free institutional credit to farmers for agricultural inputs, production expenses, and emergency cash requirements.",
        "eligibility": "All farmers, joint borrowers, tenant farmers, oral lessees, and self-help groups involved in agriculture and allied activities.",
        "benefits": "Short-term crop loans up to Rs. 3 Lakh at an effective interest rate of 4% per annum upon prompt repayment (3% prompt repayment incentive).",
        "how_to_apply": "Submit one-page application form with identity proof and land records to any commercial bank, cooperative bank, or RRB branch.",
        "official_url": "https://www.myscheme.gov.in/schemes/kcc",
        "applicable_states": "All",
        "min_land_acres": 0.0,
        "max_land_acres": 9999.0
    },
    {
        "name": "e-NAM (National Agriculture Market)",
        "category": "Market & Trading",
        "description": "Pan-India electronic trading portal networking existing APMC mandis to create a unified national market for agricultural commodities.",
        "eligibility": "Any farmer or farmer producer organization (FPO) with agricultural produce to sell.",
        "benefits": "Better price discovery through transparent online bidding, access to buyers nationwide, and electronic weighing and payment.",
        "how_to_apply": "Register online at enam.gov.in or directly at any e-NAM integrated mandi gate with bank passbook and identity proof.",
        "official_url": "https://www.enam.gov.in",
        "applicable_states": "All",
        "min_land_acres": 0.0,
        "max_land_acres": 9999.0
    },
    {
        "name": "PM-KUSUM (Pradhan Mantri Kisan Urja Suraksha evam Utthaan Mahabhiyan)",
        "category": "Solar & Energy",
        "description": "Enables farmers to install standalone solar agriculture pumps or solarize existing grid-connected agriculture pumps and earn by selling excess power.",
        "eligibility": "Individual farmers, groups of farmers, FPOs, and water user associations having cultivable land.",
        "benefits": "Up to 60% total subsidy (30% Central + 30% State) for standalone solar pumps; farmer pays only 10% cash and 30% loan.",
        "how_to_apply": "Apply through State Renewable Energy Development Agencies (e.g. MEDA, UPNEDA, HAREDA) online portals.",
        "official_url": "https://pmkusum.mnre.gov.in",
        "applicable_states": "All",
        "min_land_acres": 0.5,
        "max_land_acres": 50.0
    },
    {
        "name": "Agriculture Infrastructure Fund (AIF)",
        "category": "Infrastructure",
        "description": "Medium to long-term debt financing facility for investment in viable projects for post-harvest management infrastructure and community farming assets.",
        "eligibility": "Primary Agricultural Credit Societies, FPOs, Agri-entrepreneurs, startups, and individual farmers.",
        "benefits": "Interest subvention of 3% per annum for loans up to Rs. 2 Crore for a maximum period of 7 years, plus CGTMSE credit guarantee fee coverage.",
        "how_to_apply": "Register and submit detailed project proposal on the AIF online portal (agriinfra.dac.gov.in).",
        "official_url": "https://agriinfra.dac.gov.in",
        "applicable_states": "All",
        "min_land_acres": 0.0,
        "max_land_acres": 9999.0
    },
    {
        "name": "Paramparagat Krishi Vikas Yojana (PKVY)",
        "category": "Organic Farming",
        "description": "Promotes organic farming through cluster approach and PGS (Participatory Guarantee System) certification without chemical inputs.",
        "eligibility": "Farmers willing to form clusters of 50 or more acres and adopt non-chemical organic practices.",
        "benefits": "Financial assistance of Rs. 50,000 per hectare over 3 years, of which Rs. 31,000/ha is directly provided for organic inputs.",
        "how_to_apply": "Contact District Agriculture Office or State Organic Certification Agency to join an existing or new PKVY cluster.",
        "official_url": "https://dmsfulfillment.dac.gov.in/pkvy/",
        "applicable_states": "All",
        "min_land_acres": 0.5,
        "max_land_acres": 5.0
    },
    {
        "name": "Rashtriya Krishi Vikas Yojana (RKVY-RAFTAAR)",
        "category": "General Development & Innovation",
        "description": "Strengthens infrastructure in agriculture and allied sectors, promotes agri-business entrepreneurship, and incubates innovative agri-startups.",
        "eligibility": "Agri-entrepreneurs, farmer collectives, startups, and agricultural youth groups.",
        "benefits": "Financial seed grant support up to Rs. 5 Lakh for ideation stage and up to Rs. 25 Lakh for prototype/growth stage agri-startups.",
        "how_to_apply": "Apply through designated Knowledge Partners (KPs) and RKVY-RAFTAAR Agribusiness Incubators (R-ABIs).",
        "official_url": "https://rkvy.nic.in",
        "applicable_states": "All",
        "min_land_acres": 0.0,
        "max_land_acres": 9999.0
    },
    {
        "name": "National Mission for Sustainable Agriculture (NMSA)",
        "category": "Climate Resilience",
        "description": "Enhances agricultural productivity in rainfed areas focusing on integrated farming, water use efficiency, and soil health management.",
        "eligibility": "Small and marginal farmers residing in dryland, rainfed, and climate-vulnerable agro-climatic zones.",
        "benefits": "Subsidy for agroforestry, rainwater harvesting ponds, vermicompost units, and livestock integration.",
        "how_to_apply": "Submit application to the District Level Executive Committee (DLEC) through Block Agriculture Officer.",
        "official_url": "https://nmsa.dac.gov.in",
        "applicable_states": "All",
        "min_land_acres": 0.0,
        "max_land_acres": 15.0
    },
    {
        "name": "Sub-Mission on Agricultural Mechanization (SMAM)",
        "category": "Farm Machinery",
        "description": "Increases the reach of farm mechanization to small and marginal farmers and establishes custom hiring centers (CHCs) in low-mechanized regions.",
        "eligibility": "Individual farmers (preference to SC, ST, small, marginal and women farmers) and cooperative societies.",
        "benefits": "Subsidy of 40% to 50% on purchase of agricultural tractors, power tillers, rotavators, seed drills, and harvester implements.",
        "how_to_apply": "Register on the centralized SMAM portal (agrimachinery.nic.in) with Aadhaar and bank details.",
        "official_url": "https://agrimachinery.nic.in",
        "applicable_states": "All",
        "min_land_acres": 0.0,
        "max_land_acres": 9999.0
    },
    {
        "name": "Mission for Integrated Development of Horticulture (MIDH)",
        "category": "Horticulture",
        "description": "Holistic growth of the horticulture sector including fruits, vegetables, root and tuber crops, mushrooms, spices, and flowers.",
        "eligibility": "Farmers and growers undertaking commercial horticulture, greenhouse nursery, or cold storage projects.",
        "benefits": "Up to 40% to 50% capital subsidy for polyhouses, shade nets, packhouses, cold rooms, and elite planting materials.",
        "how_to_apply": "Submit proposal to State Horticulture Mission (SHM) or National Horticulture Board (NHB).",
        "official_url": "https://midh.gov.in",
        "applicable_states": "All",
        "min_land_acres": 0.25,
        "max_land_acres": 25.0
    },
    {
        "name": "Pradhan Mantri Matsya Sampada Yojana (PMMSY)",
        "category": "Allied Sectors - Aquaculture",
        "description": "Sustainable and responsible development of fisheries and aquaculture sector for boosting farmer inland income.",
        "eligibility": "Fishers, fish farmers, fish workers, SHGs, and agricultural landowners wishing to excavate freshwater aquaculture ponds.",
        "benefits": "Government financial assistance of 40% (General) to 60% (SC/ST/Women) of the unit cost for pond construction and input support.",
        "how_to_apply": "Apply through District Fisheries Office or online via PMMSY MIS portal.",
        "official_url": "https://pmmsy.dof.gov.in",
        "applicable_states": "All",
        "min_land_acres": 0.5,
        "max_land_acres": 10.0
    }
]

def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        print("Importing Central Agriculture Schemes...")
        count = 0
        for item in SCHEMES_DATA:
            content = f"{item['name']}{item['category']}{item['description']}{item['eligibility']}{item['benefits']}"
            content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
            
            existing = db.query(Scheme).filter(Scheme.name == item["name"]).first()
            if not existing:
                s = Scheme(
                    name=item["name"],
                    category=item["category"],
                    description=item["description"],
                    eligibility=item["eligibility"],
                    benefits=item["benefits"],
                    how_to_apply=item["how_to_apply"],
                    official_url=item["official_url"],
                    applicable_states=item["applicable_states"],
                    min_land_acres=item["min_land_acres"],
                    max_land_acres=item["max_land_acres"],
                    is_active=True,
                    last_verified=None, # Left empty for student verification per Section 7
                    content_hash=content_hash
                )
                db.add(s)
                count += 1
            else:
                existing.content_hash = content_hash
        db.commit()
        print(f"Successfully seeded {count} government schemes into database.")
    finally:
        db.close()

if __name__ == "__main__":
    main()
