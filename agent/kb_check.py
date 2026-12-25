"""Check that every knowledge base article has an id and a title: python -m agent.kb_check"""

from agent import config


def main() -> int:
    articles = sorted((config.DATA_DIR / "kb").glob("*.md"))
    broken = []
    for article in articles:
        lines = article.read_text().splitlines()
        if not any(line.startswith("id: ") for line in lines) or not any(line.startswith("# ") for line in lines):
            broken.append(article.name)
    for name in broken:
        print(f"missing id or title: {name}")
    if broken:
        return 1
    print(f"{len(articles)} articles ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
