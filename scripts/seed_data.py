#!/usr/bin/env python3
"""Historical record of the first import. NOT the source of truth.

docs/data/companies.json has since been corrected and is edited through add_company.py.
This script writes data/seed_snapshot.json for comparison and never touches published data.

44 records are from the Government of Canada's Nov 26 2026 announcement.
Other records use an official company-owned webpage for evidence.
This file deliberately includes no code or data from the inspiration repository.
"""
import json
from pathlib import Path

GOV = 'https://www.canada.ca/en/innovation-science-economic-development/news/2026/11/backgrounder-government-of-canada-supports-44-canadian-companies-using-ai-to-transform-industries-and-create-jobs.html'
CHECKED = '2026-12-24'

# name | city | province | category | concise original summary | tags (comma separated)
GOV_ROWS = '''CharliAI|Vancouver|BC|Fintech|AI infrastructure for financial workflows and decisions.|Agents,Finance,Automation
Spare Labs|Vancouver|BC|Mobility & Transport|Software and AI for on-demand public transit operations.|Optimization,Transit,Routing
EarthDaily Analytics|Vancouver|BC|Geospatial|Geospatial AI for agriculture, environmental observation and infrastructure.|Satellite,Remote sensing,Earth observation
Alpine Pacific Trading|Toronto|ON|Enterprise AI|Automates construction-related business workflows using conversational interfaces.|Automation,NLP,Construction
Milk Moovement|Halifax|NS|AgTech|Optimizes dairy logistics, scheduling and supply chain decisions.|Optimization,Logistics,Agriculture
ACTO|Toronto|ON|Healthcare & Bio|AI agents for pharmaceutical commercial engagement and professional training.|Agents,Pharma,Training
Arolytics|Calgary|AB|Climate & Energy|Uses data and AI to help energy producers manage methane emissions.|Energy,Analytics,Emissions
Basetwo|Mississauga|ON|Industrial AI|AI-based production optimization for industrial manufacturing.|Digital twins,Manufacturing,Optimization
Telem61|St. John's|NL|Media & Creative|AI-supported coaching and feedback through interactive games.|Gaming,Training,Simulation
Procurify|Vancouver|BC|Enterprise AI|Procurement software with automated purchasing workflows.|Agents,Procurement,Automation
TRIYO|Toronto|ON|Fintech|Automates financial-crime and compliance workflows.|Finance,Compliance,Automation
e-Zinc|Mississauga|ON|Climate & Energy|Develops intelligent tools for testing long-duration energy storage.|Energy,Analytics,Batteries
MyantX|Mississauga|ON|Healthcare & Bio|Wearable health technology using AI-supported physiological monitoring.|Wearables,Healthcare,ML
OPTT|Kingston|ON|Healthcare & Bio|AI-assisted digital tools for accessible mental health care.|Healthcare,NLP,Digital health
Swift Medical|Toronto|ON|Healthcare & Bio|Computer vision and AI for wound assessment and clinical workflows.|Computer vision,Medical imaging,Healthcare
Ambyint|Calgary|AB|Climate & Energy|AI optimization of oil and gas well operations.|Optimization,Energy,Automation
Variational AI|Vancouver|BC|Healthcare & Bio|Generative models for small-molecule drug discovery.|Generative AI,Drug discovery,Biotech
Technical Consultants and Experts Group|North York|ON|Healthcare & Bio|AI medical interpretation, transcription and reporting tools.|Speech,NLP,Healthcare
Foqus Technologies|Kitchener|ON|Healthcare & Bio|Machine learning for faster MRI acquisition and reconstruction.|Medical imaging,Computer vision,MRI
iicontent|Scarborough|ON|Enterprise AI|Makes fragmented procurement data easier to search and use.|Search,Data processing,Procurement
Novarc Technologies|Burnaby|BC|Robotics|Robot welding systems augmented by intelligent control.|Robotics,Automation,Manufacturing
iNAGO|Toronto|ON|LLMs & Agents|Conversational AI assistants for vehicles and industrial systems.|NLP,Voice,Agents
Qohash|Québec City|QC|Cybersecurity|Automated data risk monitoring and sensitive information protection.|Security,Data protection,Analytics
OnDeck Fisheries AI|Vancouver|BC|Computer Vision|Video and image analysis for fisheries and marine observation.|Computer vision,Ocean,Wildlife
OneCup AI|Toronto|ON|Computer Vision|AI video monitoring for animal research and health.|Computer vision,Animal health,Video
Mycroft Technologies|Toronto|ON|Cybersecurity|AI-powered monitoring for cyber risk and compliance.|Security,Compliance,Agents
CircuitIQ|Sudbury|ON|Industrial AI|AI-supported identification and mapping of electrical circuits.|Computer vision,Construction,Mapping
ReelData|Dartmouth|NS|AgTech|Machine-learning systems for monitoring and managing aquaculture.|Aquaculture,Computer vision,Optimization
Fiddlehead Technology|Moncton|NB|Mobility & Transport|Applies AI to freight inspection and border risk screening.|Logistics,Risk,Optimization
Carbon Chit|Calgary|AB|Climate & Energy|Uses machine learning to recognize travel modes for carbon rewards.|Climate,Transport,ML
Tulip|Kitchener|ON|Enterprise AI|Retail software with AI-assisted customer insights and employee workflows.|Retail,Agents,Personalization
SenseNet|North Vancouver|BC|Computer Vision|Vision-based wildfire detection and monitoring systems.|Computer vision,Climate,Monitoring
Discovery Loft|Toronto|ON|Mobility & Transport|AI-driven tools for vehicle inspections and fleet workflows.|Computer vision,Automotive,Inspection
ProteinQure|Toronto|ON|Healthcare & Bio|Generative computational design for protein and peptide therapies.|Drug discovery,Generative AI,Proteins
Vendasta|Saskatoon|SK|Enterprise AI|AI assistants for marketing and customer communication workflows.|Agents,Marketing,Automation
Ecopia AI|Toronto|ON|Geospatial|AI-generated high-resolution geographic maps from imagery.|Computer vision,Mapping,Geospatial
Solutions Petal|Québec City|QC|Healthcare & Bio|AI orchestration tools for clinical scheduling and operational workflows.|Healthcare,Agents,Optimization
Draftaid|Ancaster|ON|Industrial AI|Generative CAD technology trained on boundary-representation geometry.|CAD,Generative AI,Manufacturing
HandyMetrics|Toronto|ON|Healthcare & Bio|Clinical safety analytics and hand-hygiene monitoring.|Healthcare,Monitoring,Predictive analytics
Envision AI|Montréal|QC|Computer Vision|Multimodal video understanding, indexing and content workflows.|Video,VLM,Multimodal
Talem AI|Sydney|NS|Fintech|Computer vision for crash assessment, injury and insurance predictions.|Computer vision,Insurance,Forecasting
Flare|Montréal|QC|Cybersecurity|AI-based cyber-threat exposure detection and prioritization.|Security,Threat intelligence,Automation
Super GeoAI|Saskatoon|SK|AgTech|AI-assisted visual crop and agricultural field observations.|Computer vision,Agriculture,Remote sensing
Moonlite Media|Winnipeg|MB|Media & Creative|Prompt-driven multimedia generation supported by Canadian compute.|Generative AI,Media,Creative tools'''

# Source is from a first-party website. City is supported by source or official corporate information.
ADDITIONAL = [
 ('Cohere','Toronto','ON','LLMs & Agents','Enterprise foundation models, retrieval and agentic applications.','LLM,Foundation models,RAG','https://cohere.com/','https://cohere.com/about'),
 ('Sanctuary AI','Vancouver','BC','Robotics','Physical AI software and dexterous industrial robotic systems.','Robotics,Embodied AI,Computer vision','https://sanctuary.ai/','https://sanctuary.ai/about-us/'),
 ('Inverted AI','Vancouver','BC','Mobility & Transport','Generative simulation of realistic traffic agents for autonomous vehicle development.','Simulation,World models,Autonomy','https://www.inverted.ai/','https://www.inverted.ai/company'),
 ('TetraGen Robotics','Winnipeg','MB','Robotics','Autonomous robotic welding using 3D vision and AI-driven motion planning.','Robotics,Computer vision,Motion planning','https://www.tetragen.ai/','https://www.tetragen.ai/contact'),
 ('Picketa Systems','Fredericton','NB','AgTech','Fast plant nutrient analysis and data tools for agriculture.','Agriculture,Diagnostics,Analytics','https://www.picketa.com/','https://www.picketa.com/contact-us'),
 ('AltaML','Edmonton','AB','Enterprise AI','Applied AI development and deployment for industry and government.','ML engineering,Agents,Applied AI','https://altaml.com/','https://altaml.com/about'),
 ('Solink','Ottawa','ON','Computer Vision','Cloud-based video intelligence connecting cameras and business operations.','Computer vision,Video,Security','https://solink.com/','https://solink.com/resources/solink-strengthens-ai-leadership-with-ottawa-expansion/'),
 ('Waabi','Toronto','ON','Mobility & Transport','End-to-end physical AI technology for autonomous trucking.','Autonomy,Simulation,Robotics','https://waabi.ai/','https://waabi.ai/'),
 ('Tracktile','Charlottetown','PE','Industrial AI','AI-assisted production, inventory and forecasting for food manufacturers.','Manufacturing,Forecasting,Supply chain','https://tracktile.io/','https://www.tracktile.io/blog/tracktile-seed-funding'),
 ('Fireweed AI','Whitehorse','YT','ML Infrastructure','Governance-first AI infrastructure for sovereignty-sensitive organizations.','Data sovereignty,Infrastructure,Agents','https://www.fireweedai.ca/','https://www.fireweedai.ca/about'),
 ('EdgeAI Labs','Inuvik','NT','ML Infrastructure','Arctic-ready edge computing and AI systems tested under remote conditions.','Edge AI,Hardware,Infrastructure','https://edgeailabs.ca/','https://www.inuvik.ca/business-directory/business-directory-details-page/?directoryId=TNT-TOI-00000219-6212EBD8-6F03-4A8E-B877-F33B8FC61ECA'),
 ('AingA.I. Indigenous Languages Labs','Iqaluit','NU','LLMs & Agents','Inuit-led language AI for Inuktitut interpretation and translation.','Speech,Translation,Language AI',None,'https://www.rcinet.ca/eye-on-the-arctic/2025/08/28/inuit-innovators-turn-to-ai-to-revitalize-inuktitut/'),
]

CITIES = {
 'Charlottetown':(46.2382,-63.1311), 'Whitehorse':(60.7212,-135.0568), 'Inuvik':(68.3607,-133.7230), 'Iqaluit':(63.7467,-68.5170),
 'Vancouver': (49.2827,-123.1207), 'Burnaby':(49.2488,-122.9805), 'North Vancouver':(49.3200,-123.0724),
 'Toronto':(43.6532,-79.3832),'Mississauga':(43.5890,-79.6441),'North York':(43.7615,-79.4111),
 'Scarborough':(43.7764,-79.2318),'Kitchener':(43.4516,-80.4925),'Kingston':(44.2312,-76.4860),
 'Sudbury':(46.4917,-80.9930),'Ancaster':(43.2183,-79.9873), 'Ottawa':(45.4215,-75.6972),
 'Montréal':(45.5019,-73.5674),'Québec City':(46.8139,-71.2082), 'Calgary':(51.0447,-114.0719),
 'Edmonton':(53.5461,-113.4938),'Halifax':(44.6488,-63.5752),'Dartmouth':(44.6661,-63.5677),
 'Sydney':(46.1368,-60.1942),'Moncton':(46.0878,-64.7782),'Fredericton':(45.9636,-66.6431),
 "St. John's":(47.5615,-52.7126),'Saskatoon':(52.1332,-106.6700),'Winnipeg':(49.8951,-97.1384),
}

def slug(s):
    import re, unicodedata
    s = unicodedata.normalize('NFKD', s).encode('ascii','ignore').decode('ascii').lower()
    return re.sub(r'[^a-z0-9]+','-',s).strip('-')

def make(name,city,province,category,description,tags,website,source,source_type):
    lat, lng = CITIES[city]
    return {'id':slug(name),'name':name,'city':city,'province':province,'country':'CA',
            'lat':lat,'lng':lng,'category':category,'tags':tags.split(','),
            'description':description,'website':website,'careers':None,'github':None,
            'evidence':[{'url':source,'type':source_type,'checked_on':CHECKED}],
            'status':'listed','last_checked':CHECKED}

rows=[]
for line in GOV_ROWS.strip().splitlines():
    p=line.split('|')
    assert len(p)==6, p
    rows.append(make(*p,website=None,source=GOV,source_type='government listing'))
assert len(rows)==44, len(rows)
for vals in ADDITIONAL:
    kind = 'independent news report' if vals[0].startswith('AingA.I.') else ('municipal business directory' if vals[0] == 'EdgeAI Labs' else 'official company website')
    rows.append(make(*vals,source_type=kind))
rows.sort(key=lambda r:r['name'].casefold())
out=Path(__file__).resolve().parents[1]/'data/seed_snapshot.json'
out.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print('Wrote',len(rows),'original seed records to',out)
