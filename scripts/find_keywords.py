#!/usr/bin/env python3
"""Suggest hidden search keywords by reading each company's own website.

Writes {id: {keyword: page URL}} for a person to review. It never edits the dataset.
Usage: python3 scripts/find_keywords.py [--id ID ...] [--output keywords.json]
"""
import argparse
import html
import http.client
import json
import re
import time
import urllib.parse
import urllib.request
import urllib.robotparser
from concurrent.futures import ThreadPoolExecutor

from common import load_companies

AGENT = 'CanadianAIAtlas/0.2'
MAX_PAGES = 14
SECONDS_PER_SITE = 40
USEFUL = re.compile(r'product|platform|solution|technolog|research|about|feature|how-it|science|publication|use-case|industr|docs|model|\bai\b|career|service', re.I)
SKIP = re.compile(r'\.(pdf|png|jpe?g|svg|zip|mp4|webp|css|js|xml)$|privacy|terms|cookie|login|/tag/|/author/|/blog/|/news/|/press', re.I)
# Acronyms are case-sensitive so that "rag" or "gan" inside prose is not counted.
VOCABULARY = {
    'VLM': r'\bVLMs?\b|(?i:vision[- ]language)',
    'VLA': r'(?i:vision[- ]language[- ]action)|\bVLA (?:model|polic)',
    'LLM': r'\bLLMs?\b|(?i:large language models?)',
    'SLM': r'\bSLMs\b|(?i:small language models?)',
    'RAG': r'\bRAG\b|(?i:retrieval[- ]augmented)',
    'Multimodal': r'(?i:multi-?modal (?:ai|model|data|learning|foundation|video|understanding|llm|search|retrieval))',
    'Foundation models': r'(?i:foundation(?:al)? models?)',
    'Generative AI': r'(?i:generative ai|\bgen ?ai\b)',
    'Diffusion models': r'(?i:(?:latent |stable )?diffusion models?|stable diffusion)',
    'World models': r'(?i:world models?\b)',
    'AI agents': r'(?i:\bai agents?\b|agentic)',
    'MCP': r'\bMCP\b|(?i:model context protocol)',
    'Knowledge graphs': r'(?i:knowledge graphs?)',
    'Semantic search': r'(?i:semantic search|vector (?:search|database))',
    'NLP': r'\bNLP\b|(?i:natural language processing)',
    'OCR': r'\bOCR\b|(?i:optical character recognition|intelligent document processing)',
    'Speech recognition': r'\bASR\b|(?i:speech recognition|speech[- ]to[- ]text)',
    'Text to speech': r'(?i:text[- ]to[- ]speech|voice synthesis|speech synthesis)',
    'Voice AI': r'(?i:voice (?:ai|agents?)\b)',
    'Computer vision': r'(?i:computer vision|machine vision)',
    'Object detection': r'(?i:object detection)',
    'Segmentation': r'(?i:(?:image|semantic|instance|automated|automatic) segmentation)',
    'Pose estimation': r'(?i:pose estimation)',
    'Facial recognition': r'(?i:faci?al recognition|face recognition)',
    '3D reconstruction': r'(?i:3d reconstruction|gaussian splat|\bnerf\b|photogrammetry)',
    'LiDAR': r'(?i:\blidar\b)',
    'SLAM': r'\bSLAM\b',
    'Hyperspectral imaging': r'(?i:hyperspectral)',
    'Drones': r'(?i:\bdrones?\b|\buavs?\b)',
    'Humanoid robots': r'(?i:humanoid)',
    'Reinforcement learning': r'(?i:reinforcement learning)',
    'Deep learning': r'(?i:deep learning|neural networks?)',
    'Federated learning': r'(?i:federated learning)',
    'Causal AI': r'(?i:causal (?:ai|inference|machine learning))',
    'Explainable AI': r'(?i:explainable ai|explainability|\bxai\b)',
    'Time series': r'(?i:time[- ]series)',
    'Anomaly detection': r'(?i:anomaly detection|detect(?:s|ing)? anomalies)',
    'Predictive maintenance': r'(?i:predictive maintenance)',
    'Digital twins': r'(?i:digital twins?)',
    'Synthetic data': r'(?i:synthetic data)',
    'Edge AI': r'(?i:(?<!cutting-)(?<!cutting )\bedge (?:ai|computing|inference)\b|on-device (?:ai|inference))',
    'MLOps': r'(?i:\bmlops\b)',
    'AI safety': r'(?i:ai safety|responsible ai|ai governance)',
    'Quantum': r'(?i:quantum (?:computing|machine learning|computer))',
    'Protein design': r'(?i:protein (?:design|folding|engineering))',
    'Recommendation systems': r'(?i:recommend(?:ation|er) (?:engine|system)s?|personali[sz]ed recommendations)',
    'Fraud detection': r'(?i:fraud detection|detect(?:ing)? fraud)',
    'Copilot': r'(?i:\bai co-?pilot)',
    'Image generation': r'(?i:\b(?:ai )?image (?:generation|generator|synthesis)\b|text[- ]to[- ]image\b|generat(?:e|es|ing) (?:[\w-]+ )?images\b|ai[- ]generated images?|\bgenerative (?:image|fill))',
    'Video generation': r'(?i:\bvideo (?:generation|generator|synthesis)\b|(?:text|image)[- ]to[- ]video|generat(?:e|es|ing) (?:[\w-]+ )?videos\b|\bgenerative video|\bai[- ]generated videos?)',
    '3D generation': r'(?i:text[- ]to[- ]3d|image[- ]to[- ]3d|generative 3d|\b3d generation|generat(?:e|es|ing) (?:a |precise )?3d (?:models?|assets?|scenes?))',
    'Audio generation': r'(?i:\b(?:audio|music|midi|sound) generation|text[- ]to[- ](?:music|audio)|generative (?:audio|music)|ai music)',
    'Code generation': r'(?i:\bcode generation|\bai coding\b|\bcoding (?:agents?|assistants?)|vibe[- ]coding)',
    'Synthetic media': r'(?i:synthetic media|deep-?fakes?|visual dubbing|lip[- ]sync)',
    'Voice cloning': r'(?i:voice clon(?:e|es|ing)|cloned voices?)',
    'AI avatars': r'(?i:\bai avatars?|digital humans?\b|virtual humans?\b|talking avatars?)',
    'Image editing': r'(?i:\bimage editing|inpainting|outpainting|background remov(?:al|er))',
    'Super-resolution': r'(?i:super[- ]resolution|image upscal|ai upscal|video upscal)',
    'Text to SQL': r'(?i:text[- ]to[- ]sql|natural language to sql)',
    'Fine-tuning': r'(?i:fine[- ]?tun(?:e|es|ed|ing) (?:[\w-]+ ){0,4}(?:llms?|models?|ai)\b|(?:models?|llms?) fine[- ]?tuning|(?:llms?|models?) (?:[\w-]+ ){0,2}fine[- ]?tuned)|\b(?:L|Q)oRA\b',
    'Post-training': r'(?i:\bpost[- ]training\b|\bpost[- ]trained (?:models?|llms?))',
    'Pre-training': r'(?i:\bpre-?train(?:ing|ed) (?:[\w-]+ ){0,3}(?:models?|llms?|networks?|transformers?)|\bpre-?training\b(?! (?:and post-training )?(?:program|session|course)))',
    'Distillation': r'(?i:(?:knowledge|model) distillation|distill(?:ed|ing) (?:[\w-]+ ){0,2}models?)',
    'Quantization': r'(?i:model quanti[sz]ation|quanti[sz]ed models?|quanti[sz]ation[- ]aware|\bquanti[sz]ation\b(?=[^.]{0,80}(?:model|inference|pruning)))',
    'Model compression': r'(?i:model compression|model pruning|neural network (?:compression|pruning)|compress(?:es|ed|ing)? (?:[\w-]+ ){0,2}(?:ai|llm|neural)\b)',
    'RLHF': r'\bRLHF\b|\bRLAIF\b|(?i:human feedback \(|reinforcement learning from human)',
    'Preference optimization': r'(?i:preference optimi[sz]ation)|\bGRPO\b',
    'Transfer learning': r'(?i:transfer learning)',
    'Few-shot learning': r'(?i:(?:few|zero)[- ]shot)',
    'Self-supervised learning': r'(?i:self[- ]supervised|contrastive learning)',
    'Unsupervised learning': r'(?i:(?<!self-)unsupervised (?:learning|machine|model|clustering))',
    'Active learning': r'(?i:active learning (?:loop|model|algorithm|framework|pipeline|approach|to|for)|bayesian active learning)',
    'Continual learning': r'(?i:continual learning|lifelong learning (?:model|agent|algorithm)|online learning algorithm)',
    'Meta-learning': r'(?i:\bmeta-learning)',
    'Imitation learning': r'(?i:imitation learning|behaviou?r(?:al)? cloning|learning from demonstration)',
    'Distributed training': r'(?i:distributed (?:model )?training|multi-gpu training|training clusters?)',
    'Data labelling': r'(?i:data (?:label+ing|annotation)|image annotation|annotation (?:tool|platform)|auto-?label+ing)',
    'Data augmentation': r'(?i:data augmentation)',
    'AutoML': r'\bAutoML\b|(?i:automated machine learning)',
    'Reasoning models': r'(?i:reasoning models?\b|chain[- ]of[- ]thought|multi-?step reasoning|test-time compute)',
    'Tool calling': r'(?i:(?:tool|function)[- ]calling|tool[- ]use\b(?=[^.]{0,60}(?:agent|model|llm)))',
    'Multi-agent systems': r'(?i:multi[- ]?agent|agent orchestration|agent swarm|agent-to-agent)',
    'Browser agents': r'(?i:browser agents?|computer[- ]use agents?|web agents?|browser automation)',
    'Prompt engineering': r'(?i:prompt (?:engineering|management|optimi[sz]ation|tuning))',
    'LLM security': r'(?i:prompt injection|\bai red[- ]team|\bllm security|\bai security\b|\bai firewall)',
    'Guardrails': r'(?i:(?:ai|llm|safety|built-in|agent) guardrails?|guardrails? for)',
    'LLM evaluation': r'(?i:(?:llm|model|ai|agent) (?:evaluation|evals)\b|evaluat(?:e|ing) (?:llms?|ai models?|ai agents?))',
    'LLM observability': r'(?i:(?:llm|ai|agent|model) observability)',
    'Embeddings': r'(?i:(?:vector|text|word|image|semantic|graph|neural) embeddings?|embedding (?:models?|space)|\bembeddings\b)',
    'Vector database': r'(?i:vector (?:database|store|db|index))',
    'Reranking': r'(?i:\bre-?rank(?:er|ers|ing)\b)',
    'Long context': r'(?i:long[- ]context)',
    'Context engineering': r'(?i:context engineering|agent memory|long-term memory for)',
    'Private AI': r'(?i:private (?:ai|llms?)\b|on-prem(?:ise|ises)? (?:ai|llm|deployment)|air-gapped|self-hosted (?:ai|llm|model))',
    'Sovereign AI': r'(?i:sovereign (?:ai|canadian ai|cloud|compute))',
    'Open-source models': r'(?i:open[- ](?:source|weights?) (?:ai )?(?:llms?|(?:language |foundation )?models?))',
    'Transformers': r'(?i:transformer[- ](?:based|model|architecture|network)s?|vision transformers?|\btransformers\b(?=[^.]{0,60}(?:model|attention|neural|deep)))',
    'Mixture of experts': r'(?i:mixture[- ]of[- ]experts)',
    'State space models': r'(?i:state[- ]space models?)',
    'GAN': r'\bGANs?\b(?=[^.]{0,80}(?i:model|network|image|learning|generat))|(?i:generative adversarial)',
    'Autoencoders': r'(?i:auto-?encoders?\b)',
    'CNN': r'(?i:convolutional neural|convolutional network)|\bCNNs\b',
    'LSTM': r'\bLSTMs?\b|(?i:recurrent neural)',
    'Graph neural networks': r'(?i:graph neural|graph (?:machine|deep) learning)|\bGNNs?\b',
    'Bayesian methods': r'(?i:\bbayesian\b)',
    'Gradient boosting': r'(?i:gradient boost|xgboost|random forests?|decision trees?\b(?=[^.]{0,60}(?:model|learning)))',
    'Evolutionary algorithms': r'(?i:(?:genetic|evolutionary) algorithms?)',
    'Neuro-symbolic AI': r'(?i:neuro-?symbolic|symbolic ai)',
    'Physics-informed ML': r'(?i:physics[- ](?:informed|based ai|based machine|ai\b)|hybrid physics)',
    'Mathematical optimization': r'(?i:mathematical optimi[sz]ation|operations research|combinatorial optimi[sz]ation|(?:integer|linear|constraint) programming|optimi[sz]ation (?:algorithms?|engine|solver))',
    'Monte Carlo': r'(?i:monte[- ]carlo)',
    'Clustering': r'(?i:clustering (?:algorithm|model|analysis|technique))',
    'Uncertainty quantification': r'(?i:uncertainty (?:quantification|estimation))',
    'Predictive analytics': r'(?i:predictive (?:analytics|model+ing|models?))',
    'AI inference': r'(?i:(?:ai|llm|model|ml|real-time|low-latency|gpu|token) inference|inference (?:acceleration|engine|optimi[sz]ation|server|platform|workloads?|speed))',
    'Model serving': r'(?i:model (?:serving|deployment)|deploy(?:ing)? (?:ai|ml|machine learning) models?)',
    'Model monitoring': r'(?i:model (?:monitoring|drift)|data drift)',
    'AI chips': r'(?i:\bai (?:chips?|processors?|silicon|semiconductors?|accelerator (?:chips?|cards?|hardware))\b|neural process(?:or|ing unit)|tensor processor)|\bNPUs?\b',
    'GPU computing': r'\bGPUs?\b(?=[^.]{0,80}(?i:cloud|cluster|comput|accelerat|train|infrastructure|inference))|\bCUDA\b|(?i:gpu[- ]accelerated)',
    'FPGA': r'\bFPGAs?\b',
    'Neuromorphic computing': r'(?i:neuromorphic|spiking neural|in-memory comput|compute-in-memory|analog ai)',
    'TinyML': r'(?i:\btinyml\b|embedded (?:machine learning|vision|ai\b(?! assistant)))',
    'Sentiment analysis': r'(?i:sentiment (?:analysis|detection|tracking|scoring))',
    'Entity extraction': r'(?i:(?:named )?entity (?:recognition|extraction)|information extraction|(?:data|document) extraction|extract(?:s|ing)? (?:[\w-]+ ){0,2}data from (?:[\w-]+ ){0,2}documents?)',
    'Summarization': r'(?i:summari[sz]ation|(?:ai|automatic|meeting|call|document)[- ](?:generated )?summar(?:y|ies)\b(?! of this page)|summari[sz]es? (?:[\w-]+ ){0,3}(?:documents?|calls?|meetings?|conversations?|notes?))',
    'Machine translation': r'(?i:machine translation|ai translation|real-time translation|translation (?:model|engine)|neural translation)',
    'Question answering': r'(?i:question[- ]answering)',
    'Chatbots': r'(?i:\bchat-?bots?\b)',
    'Conversational AI': r'(?i:conversational (?:ai|agents?|intelligence|assistants?))',
    'Document AI': r'(?i:document (?:ai|intelligence|processing|understanding|automation|classification))',
    'Transcription': r'(?i:\btranscri(?:ption|be|bes|bing)\b|ai scribe)',
    'Speaker recognition': r'(?i:diari[sz]ation|speaker (?:identification|recognition|verification)|voice biometric)',
    'Emotion recognition': r'(?i:emotion (?:recognition|detection|ai)|affective computing|emotional ai)',
    'Enterprise search': r'(?i:enterprise search|ai[- ]powered search|neural search|cognitive search)',
    'Generative engine optimization': r'(?i:generative engine optimi[sz]ation|answer engine optimi[sz]ation|ai search visibility)',
    'Object tracking': r'(?i:(?:object|player|multi-object|people|person) tracking|person re-identification)',
    'Image classification': r'(?i:image (?:classification|recognition))',
    'Action recognition': r'(?i:(?:action|activity|gesture|behaviou?r) recognition)',
    'Depth estimation': r'(?i:depth (?:estimation|sensing|perception|cameras?)|stereo vision)',
    'Point clouds': r'(?i:\bpoint[- ]clouds?\b)',
    'Sensor fusion': r'(?i:sensor[- ]fusion)',
    'Thermal imaging': r'(?i:thermal (?:imaging|cameras?|imagery)|infrared (?:imaging|cameras?))',
    'Satellite imagery': r'(?i:satellite (?:imagery|images?|data)|earth observation|remote sensing)',
    'Synthetic aperture radar': r'(?i:synthetic aperture|\binsar\b)|\bSAR (?:imagery|data|satellite)',
    'Defect detection': r'(?i:defect (?:detection|recognition|inspection)|detect(?:s|ing)? defects|automated (?:visual )?inspection|quality inspection)',
    'Medical imaging': r'(?i:medical imag(?:ing|es)|radiology|ultrasound (?:ai|imaging)|digital pathology)',
    'Video analytics': r'(?i:video (?:analytics|analysis|intelligence|understanding))',
    'License plate recognition': r'(?i:licen[sc]e plate|number plate recognition)|\bALPR\b|\bANPR\b',
    'Motion capture': r'(?i:motion capture|markerless|motion tracking)',
    'Visual search': r'(?i:visual search|image search|reverse image)',
    'Augmented reality': r'(?i:augmented reality|mixed reality)',
    'Physical AI': r'(?i:physical ai\b|embodied (?:ai|intelligence))',
    'Motion planning': r'(?i:\b(?:motion|path|trajectory) planning)',
    'Autonomous navigation': r'(?i:autonomous(?:ly)? navigat|visual navigation|indoor navigation|autonomous mobile robots?)|\bAMRs\b',
    'Robot manipulation': r'(?i:robotic (?:manipulation|grasping|arms?|picking|grippers?)|robot arms?|bin[- ]picking|dexterous)',
    'Teleoperation': r'(?i:tele-?operat(?:ion|ed))',
    'Collaborative robots': r'(?i:\bcobots?\b|collaborative robots?)',
    'Simulation': r'(?i:sim(?:ulation)?[- ]to[- ]real|simulation (?:platform|environment|engine)|ai simulation|simulated environments?)',
    'Drug discovery': r'(?i:drug (?:discovery|design|repurposing))',
    'Molecular generation': r'(?i:molecular (?:design|generation|dynamics|modell?ing)|generative chemistry|de novo (?:design|drug|molec))',
    'Genomics': r'(?i:genomics?\b|\bmulti-?omics|gene expression)',
    'Materials discovery': r'(?i:materials? (?:discovery|informatics))',
    'Clinical decision support': r'(?i:clinical decision support|ai diagnostics?\b)',
    'Brain-computer interface': r'(?i:brain[- ](?:computer|machine) interface|neurotech|neural interface)|\bEEG\b',
    'Demand forecasting': r'(?i:(?:demand|sales|inventory|load|energy|cash flow) forecast)',
    'Weather forecasting': r'(?i:weather (?:forecasting|prediction|models?))',
    'Supply chain optimization': r'(?i:supply chain (?:optimi[sz]ation|planning|intelligence))',
    'Dynamic pricing': r'(?i:dynamic pricing|price optimi[sz]ation|pricing optimi[sz]ation)',
    'Churn prediction': r'(?i:churn (?:prediction|risk|reduction)|predict(?:ing)? churn)',
    'Credit scoring': r'(?i:credit (?:scoring|risk|decisioning))',
    'Algorithmic trading': r'(?i:algorithmic trading|trading algorithm|quantitative (?:trading|finance|investing))',
    'Money laundering detection': r'(?i:anti-?money[- ]laundering)|\bAML (?:compliance|screening|monitoring|checks?)',
    'Identity verification': r'(?i:identity verification)|\bKYC\b',
    'Threat detection': r'(?i:threat (?:detection|intelligence|hunting)|intrusion detection|malware detection)',
    'Workflow automation': r'(?i:workflow automation|automate(?:s|d)? (?:[\w-]+ ){0,2}workflows?|robotic process automation)|\bRPA\b',
    'Process optimization': r'(?i:process (?:optimi[sz]ation|mining))',
    'Energy optimization': r'(?i:energy optimi[sz]ation|building automation|smart grids?\b(?! config))',
    'Precision agriculture': r'(?i:precision (?:agriculture|farming|spraying)|crop (?:monitoring|scouting|health)|yield prediction)',
    'Differential privacy': r'(?i:differential privacy|differentially private)',
    'Privacy-preserving AI': r'(?i:privacy[- ]preserving|homomorphic|confidential computing)',
    'Adversarial ML': r'(?i:adversarial (?:machine|attack|robust|ai|examples?|testing))',
    'AI detection': r'(?i:ai (?:content )?detector\b|detect(?:s|ing)? ai[- ]generated|deepfake detection|ai content detection)',
    'Bias and fairness': r'(?i:(?:ai|algorithmic|model) (?:bias|fairness)|bias detection|fairness (?:metrics|in ai))',
    'Hallucinations': r'(?i:hallucination)',
}
PATTERNS = {name: re.compile(pattern) for name, pattern in VOCABULARY.items()}


# "Your data is never used to fine-tune models" does not make fine-tuning a product.
NEGATED = re.compile(r"(?i)\b(?:not|never|no|without|isn't|aren't|don't|won't|cannot)\b[^.?!]{0,70}$")


def keyword_counts(text):
    """Return {keyword: mentions}, leaving out negated mentions."""
    counts = {}
    for name, pattern in PATTERNS.items():
        n = sum(not NEGATED.search(text[max(0, m.start() - 80):m.start()]) for m in pattern.finditer(text))
        if n:
            counts[name] = n
    return counts


def keywords_in(text):
    return list(keyword_counts(text))


def visible_text(source):
    # Pages built by scripts often say what they do only in the title and description.
    meta = re.findall(r'(?is)<meta\b[^>]*(?:description|og:title)["\'][^>]*content="([^"]*)"', source)
    source = re.sub(r'(?is)<(script|style|noscript|template)\b.*?</\1>', ' ', source)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', source + ' . '.join(['', *meta]))))


def fetch(url):
    request = urllib.request.Request(url, headers={'User-Agent': AGENT, 'Accept': 'text/html'})
    with urllib.request.urlopen(request, timeout=8) as response:
        if 'html' not in response.headers.get('Content-Type', ''):
            return response.url, ''
        return response.url, response.read(2_000_000).decode('utf-8', 'replace')


def bare_host(url):
    return re.sub(r'^www\.', '', urllib.parse.urlsplit(url).hostname or '')


def scan(company):
    """Return (id, {keyword: url}, pages read, error)."""
    start, found, pages = time.monotonic(), {}, 0
    robots = urllib.robotparser.RobotFileParser()
    try:
        request = urllib.request.Request(urllib.parse.urljoin(company['website'], '/robots.txt'), headers={'User-Agent': AGENT})
        with urllib.request.urlopen(request, timeout=8) as response:
            rules = response.read(200_000).decode('utf-8', 'replace')
        robots.parse([] if '<html' in rules.lower() else rules.splitlines())
    except (OSError, ValueError, http.client.HTTPException):
        robots.parse([])
    queue, seen, error = [company['website']], set(), ''
    while queue and pages < MAX_PAGES and time.monotonic() - start < SECONDS_PER_SITE:
        url = queue.pop(0)
        if url.rstrip('/') in seen or not robots.can_fetch(AGENT, url):
            continue
        seen.add(url.rstrip('/'))
        try:
            final, source = fetch(url)
        except (OSError, ValueError, http.client.HTTPException) as problem:
            error = error or str(problem)
            continue
        pages += 1
        for name in keywords_in(visible_text(source)):
            found.setdefault(name, final)
        if pages == 1:
            links = [urllib.parse.urldefrag(urllib.parse.urljoin(final, html.unescape(h)))[0]
                     for h in re.findall(r'<a\b[^>]*?href=["\']([^"\'#]+)', source, re.I)]
            links = [u for u in dict.fromkeys(links) if u.startswith('http') and bare_host(u) == bare_host(final) and not SKIP.search(u)]
            queue += sorted(links, key=lambda u: (not USEFUL.search(u), len(u)))
    return company['id'], found, pages, error if not pages else ''


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--id', action='append', help='only this company; repeatable')
    parser.add_argument('--output', default='keywords.json')
    args = parser.parse_args()
    rows = [c for c in load_companies() if c.get('website') and (not args.id or c['id'] in args.id)]
    with ThreadPoolExecutor(48) as pool:
        results = list(pool.map(scan, rows))
    with open(args.output, 'w', encoding='utf-8') as f:
        json.dump({i: k for i, k, _, _ in results if k}, f, ensure_ascii=False, indent=2)
    for i, _, pages, error in results:
        if not pages:
            print(f'UNREAD: {i} ({error or "blocked by robots.txt"})')
    print(f'{sum(p for _, _, p, _ in results)} pages, {sum(bool(k) for _, k, _, _ in results)} of {len(rows)} companies with keywords. Review {args.output} before using it.')


if __name__ == '__main__':
    main()
