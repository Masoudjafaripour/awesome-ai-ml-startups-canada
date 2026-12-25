#!/usr/bin/env python3
"""Suggest hidden search keywords by reading each company's own website.

Writes {id: {keyword: page URL}} for a person to review. It never edits the dataset.
Usage: python3 scripts/find_keywords.py [--id ID ...] [--output keywords.json]
"""
import argparse
import html
import json
import re
import time
import urllib.parse
import urllib.request
import urllib.robotparser
from concurrent.futures import ThreadPoolExecutor

from common import load_companies

AGENT = 'CanadianAIAtlas/0.2'
MAX_PAGES = 8
SECONDS_PER_SITE = 40
USEFUL = re.compile(r'product|platform|solution|technolog|research|about|feature|how-it|science|publication|\bai\b|career|service', re.I)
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
    'Fine-tuning': r'(?i:fine[- ]tun(?:e|ed|ing) (?:\w+ ){0,3}(?:llm|model)|model fine[- ]tuning)',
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
}
PATTERNS = {name: re.compile(pattern) for name, pattern in VOCABULARY.items()}


def keywords_in(text):
    return [name for name, pattern in PATTERNS.items() if pattern.search(text)]


def visible_text(source):
    source = re.sub(r'(?is)<(script|style|noscript|template)\b.*?</\1>', ' ', source)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', source)))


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
    except (OSError, ValueError):
        robots.parse([])
    queue, seen, error = [company['website']], set(), ''
    while queue and pages < MAX_PAGES and time.monotonic() - start < SECONDS_PER_SITE:
        url = queue.pop(0)
        if url.rstrip('/') in seen or not robots.can_fetch(AGENT, url):
            continue
        seen.add(url.rstrip('/'))
        try:
            final, source = fetch(url)
        except (OSError, ValueError) as problem:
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
    with ThreadPoolExecutor(20) as pool:
        results = list(pool.map(scan, rows))
    with open(args.output, 'w', encoding='utf-8') as f:
        json.dump({i: k for i, k, _, _ in results if k}, f, ensure_ascii=False, indent=2)
    for i, _, pages, error in results:
        if not pages:
            print(f'UNREAD: {i} ({error or "blocked by robots.txt"})')
    print(f'{sum(p for _, _, p, _ in results)} pages, {sum(bool(k) for _, k, _, _ in results)} of {len(rows)} companies with keywords. Review {args.output} before using it.')


if __name__ == '__main__':
    main()
