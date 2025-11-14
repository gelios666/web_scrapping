import requests
from bs4 import BeautifulSoup
import re
from urllib.parse import urljoin

# Определяем список ключевых слов:
KEYWORDS = ['дизайн', 'фото', 'web', 'python']

BASE_URL = "https://habr.com"
START_URL = "https://habr.com/ru/all/"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; habr-scraper/1.0; +https://example.com)"
}

# Компилируем регулярки для ключевых слов (по одному, с границами слов)
KEYWORD_PATTERNS = [re.compile(r'\b' + re.escape(k.lower()) + r'\b', re.IGNORECASE) for k in KEYWORDS]


def extract_title_and_link(article_tag):
    """Извлекаем заголовок и ссылку из тега article."""
    for h in article_tag.find_all(['h1', 'h2', 'h3']):
        a = h.find('a')
        if a and a.text.strip():
            title = a.text.strip()
            href = a.get('href') or a.get('data-href') or ''
            link = urljoin(BASE_URL, href)
            return title, link
    # fallback: первая ссылка внутри article
    a = article_tag.find('a')
    if a and a.text.strip():
        return a.text.strip(), urljoin(BASE_URL, a.get('href', ''))
    return None, None


def extract_date(article_tag):
    """Получаем дату публикации (time@datetime или текст внутри time)."""
    time_tag = article_tag.find('time')
    if time_tag:
        dt = time_tag.get('datetime')
        if dt:
            return dt.strip()
        text = time_tag.text.strip()
        if text:
            return text
    # Дата может быть в span с классом содержащим 'time' — попробуем найти
    span_time = article_tag.find('span', attrs={'class': re.compile(r'.*time.*', re.I)})
    if span_time and span_time.text.strip():
        return span_time.text.strip()
    return "дата неизвестна"


def extract_preview_text(article_tag):
    """
    Ищем краткий превью/сниппет.
    Пытаемся по известным классам, потом берем первый абзац <p>, иначе весь текст article.
    """
    # Частые классы для тела/аннотации
    candidates_classes = [
        re.compile(r'.*article-formatted-body.*', re.I),
        re.compile(r'.*tm-article-body.*', re.I),
        re.compile(r'.*post__body.*', re.I),
        re.compile(r'.*article__snippet.*', re.I),
        re.compile(r'.*article-snippet__title.*', re.I),
    ]
    for cls in candidates_classes:
        el = article_tag.find(attrs={'class': cls})
        if el and el.get_text(strip=True):
            return el.get_text(separator=' ', strip=True)

    # Попробуем первый <p>
    p = article_tag.find('p')
    if p and p.get_text(strip=True):
        return p.get_text(separator=' ', strip=True)

    # Фолбек — весь текст тега article (без лишних пробелов и заголовков)
    full_text = article_tag.get_text(separator=' ', strip=True)
    # удалим заголовочную часть, если она повторяется в тексте
    title, _ = extract_title_and_link(article_tag)
    if title:
        full_text = full_text.replace(title, '', 1).strip()
    return full_text


def matches_keywords(text):
    """Проверить, содержит ли текст хотя бы одно из ключевых слов."""
    if not text:
        return False
    lower_text = text.lower()
    for pat in KEYWORD_PATTERNS:
        if pat.search(lower_text):
            return True
    return False


def main():
    resp = requests.get(START_URL, headers=HEADERS, timeout=10)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "lxml")

    # Выбираем все article
    articles = soup.find_all('article')
    if not articles:
        # На случай, если верстка другая — попробуем альтернативно найти блоки с классом article или tm-articles-list__item
        articles = soup.find_all(attrs={'class': re.compile(r'.*(article|tm-articles-list__item).*', re.I)})

    found = []

    for art in articles:
        title, link = extract_title_and_link(art)
        if not title or not link:
            continue

        date = extract_date(art)
        preview = extract_preview_text(art)

        # Объединяем заголовок и превью в единый текст для поиска
        search_space = (title + " " + (preview or "")).lower()

        if matches_keywords(search_space):
            found.append((date, title, link))

    # Вывод
    if not found:
        print("Совпадений не найдено.")
    else:
        for date, title, link in found:
            print(f"{date} – {title} – {link}")


if __name__ == "__main__":
    main()
