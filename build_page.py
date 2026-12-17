import os
import urllib.parse
import xml.etree.ElementTree as ET
import requests

# GitHub Actions에서 입력받은 작품명 (기본값: 어쩌면 해피엔딩)
QUERY = os.environ.get("MUSICAL_TITLE", "어쩌면 해피엔딩").strip()
EXTRA = os.environ.get("EXTRA_KEYWORD", "").strip()

# 검색용 통합 키워드 (예: "랭보 2024" 또는 "랭보 예스24스테이지")
SEARCH_TERM = f"{QUERY} {EXTRA}".strip()


def fetch_wiki_summary(title: str):
    """한국어 위키백과에서 실제 작품 요약과 썸네일 이미지 가져오기"""
    try:
        search_url = "https://ko.wikipedia.org/w/api.php"
        params = {
            "action": "query",
            "list": "search",
            "srsearch": f"뮤지컬 {title}",
            "format": "json",
            "srlimit": 1,
        }
        r = requests.get(search_url, params=params, headers=HEADERS, timeout=10).json()
        hits = r.get("query", {}).get("search", [])
        if not hits:
            return None
        page_title = hits[0]["title"]

        sum_url = f"https://ko.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(page_title)}"
        sr = requests.get(sum_url, headers=HEADERS, timeout=10)
        if sr.status_code != 200:
            return None
        data = sr.json()
        return {
            "title": data.get("title", page_title),
            "extract": data.get("extract", ""),
            "thumbnail": data.get("thumbnail", {}).get("source", ""),
            "url": data.get("content_urls", {}).get("desktop", {}).get("page", ""),
        }
    except Exception as e:
        print(f"[위키 오류] {e}")
        return None


def fetch_google_news(title: str):
    """구글 뉴스 RSS에서 실제 최신 기사 제목·날짜·원문 링크 수집"""
    results = []
    q = urllib.parse.quote(f"뮤지컬 {title}")
    rss_url = f"https://news.google.com/rss/search?q={q}&hl=ko&gl=KR&ceid=KR:ko"
    try:
        resp = requests.get(rss_url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        root = ET.fromstring(resp.content)
        for item in root.findall(".//item")[:12]:
            news_title = item.findtext("title", "").strip()
            link = item.findtext("link", "").strip()
            pub_date = item.findtext("pubDate", "").strip()[:16]
            source_el = item.find("source")
            source = source_el.text if source_el is not None else "뉴스"
            if news_title and link:
                results.append({
                    "title": news_title,
                    "link": link,
                    "date": pub_date,
                    "source": source,
                })
    except Exception as e:
        print(f"[뉴스 수집 오류] {e}")
    return results


def make_links(title: str):
    """나무위키·공연DB·유튜브·예매처·SNS 정확한 검색/직통 링크 생성"""
    q = urllib.parse.quote(title)
    q_m = urllib.parse.quote(f"뮤지컬 {title}")
    return {
        # 나무위키
        "namu_musical": f"https://namu.wiki/w/{urllib.parse.quote(f'{title}(뮤지컬)')}",
        "namu_general": f"https://namu.wiki/w/{q}",
        "namu_search": f"https://namu.wiki/search?q={urllib.parse.quote(f'뮤지컬 {title}')}",
        # 공연 DB 및 예매처
        "themusical": f"https://www.themusical.co.kr/Search/Result?keyword={q}",
        "playdb": f"https://www.playdb.co.kr/playdb/playdbList.asp?sReqPlayName={q}",
        "interpark": f"https://tickets.interpark.com/contents/search?keyword={q_m}",
        "yes24": f"http://ticket.yes24.com/Pages/Search/SearchList.aspx?query={q}",
        # 유튜브 영상
        "yt_curtain": f"https://www.youtube.com/results?search_query={urllib.parse.quote(f'뮤지컬 {title} 스페셜 커튼콜')}",
        "yt_press": f"https://www.youtube.com/results?search_query={urllib.parse.quote(f'뮤지컬 {title} 프레스콜')}",
        "yt_number": f"https://www.youtube.com/results?search_query={urllib.parse.quote(f'뮤지컬 {title} 넘버')}",
        # 포스터 / 후기 / SNS
        "naver_img": f"https://search.naver.com/search.naver?where=image&query={urllib.parse.quote(f'뮤지컬 {title} 포스터')}",
        "naver_blog": f"https://search.naver.com/search.naver?where=blog&query={q_m}",
        "insta": f"https://www.google.com/search?q={urllib.parse.quote(f'site:instagram.com 뮤지컬 {title}')}",
    }


def build_html(title: str, wiki, news_list):
    links = make_links(title)

    wiki_html = ""
    if wiki:
        img_tag = (
            f"<img src='{wiki['thumbnail']}' class='poster' alt='{wiki['title']}'>"
            if wiki["thumbnail"]
            else ""
        )
        wiki_html = f"""
        <div class="card wiki-card">
          {img_tag}
          <div style="flex:1; min-width:240px;">
            <div class="section-title">📖 위키백과 작품 요약</div>
            <h2 style="margin:4px 0 10px; font-size:20px;">{wiki['title']}</h2>
            <p style="line-height:1.6; color:#ddd;">{wiki['extract']}</p>
            <a class="btn wiki" href="{wiki['url']}" target="_blank" rel="noopener">위키백과 원문 보기</a>
          </div>
        </div>
        """

    news_html = "".join(
        f"<li><strong>[{n['source']}]</strong> "
        f"<a href='{n['link']}' target='_blank' rel='noopener'>{n['title']}</a> "
        f"<span class='date'>({n['date']})</span></li>"
        for n in news_list
    ) or "<li>검색된 최신 기사가 없습니다.</li>"

    html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>뮤지컬 자료집 - {title}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Pretendard", sans-serif; background:#141418; color:#f1f1f3; margin:0; padding:24px; }}
    .wrap {{ max-width:960px; margin:0 auto; }}
    h1 {{ margin:0 0 6px; color:#ffd166; font-size:26px; }}
    .sub {{ color:#aaa; margin-bottom:24px; font-size:14px; }}
    .card {{ background:#1e1e24; border:1px solid #2f2f38; border-radius:12px; padding:20px; margin-bottom:20px; }}
    .wiki-card {{ display:flex; gap:18px; align-items:flex-start; flex-wrap:wrap; }}
    .poster {{ width:160px; border-radius:8px; object-fit:cover; }}
    .section-title {{ margin:0 0 12px; font-size:17px; color:#ffd166; font-weight:700; }}
    .grid {{ display:flex; flex-wrap:wrap; gap:10px; }}
    .btn {{ text-decoration:none; padding:10px 14px; border-radius:8px; font-size:14px; background:#2d2d37; color:#fff; border:1px solid #444; display:inline-block; }}
    .btn.namu {{ background:#00a495; border-color:#00a495; font-weight:600; }}
    .btn.yt {{ background:#c4302b; border-color:#c4302b; }}
    .btn.wiki {{ background:#3b5998; border-color:#3b5998; }}
    .btn.naver {{ background:#03c75a; border-color:#03c75a; color:#111; font-weight:600; }}
    .btn:hover {{ opacity:0.88; }}
    ul {{ padding-left:18px; margin:0; }}
    li {{ margin-bottom:10px; line-height:1.5; }}
    li a {{ color:#8ab4f8; text-decoration:none; }}
    li a:hover {{ text-decoration:underline; }}
    .date {{ color:#888; font-size:12px; }}
  </style>
</head>
<body>
  <div class="wrap">
    <h1>🎭 뮤지컬 자료집: {title}</h1>
    <div class="sub">나무위키 직통 · 위키백과 요약 · 공연 DB · 유튜브 영상 · 최신 뉴스 원문 모음</div>

    <div class="card">
      <div class="section-title">🌳 나무위키 바로가기 (줄거리 · 출연진 · 넘버 정리)</div>
      <div class="grid">
        <a class="btn namu" href="{links['namu_musical']}" target="_blank" rel="noopener">{title}(뮤지컬) 문서 열기</a>
        <a class="btn namu" href="{links['namu_general']}" target="_blank" rel="noopener">{title} 기본 문서 열기</a>
        <a class="btn" href="{links['namu_search']}" target="_blank" rel="noopener">나무위키 내 검색</a>
      </div>
    </div>

    {wiki_html}

    <div class="card">
      <div class="section-title">📚 공연 DB · 캐스팅 · 예매처</div>
      <div class="grid">
        <a class="btn" href="{links['themusical']}" target="_blank" rel="noopener">더뮤지컬 검색</a>
        <a class="btn" href="{links['playdb']}" target="_blank" rel="noopener">플레이디비 (캐스팅 DB)</a>
        <a class="btn" href="{links['interpark']}" target="_blank" rel="noopener">인터파크 티켓</a>
        <a class="btn" href="{links['yes24']}" target="_blank" rel="noopener">예스24 티켓</a>
      </div>
    </div>

    <div class="card">
      <div class="section-title">🎬 스페셜 커튼콜 · 프레스콜 · 넘버 영상</div>
      <div class="grid">
        <a class="btn yt" href="{links['yt_curtain']}" target="_blank" rel="noopener">▶ 스페셜 커튼콜</a>
        <a class="btn yt" href="{links['yt_press']}" target="_blank" rel="noopener">▶ 프레스콜</a>
        <a class="btn yt" href="{links['yt_number']}" target="_blank" rel="noopener">▶ 넘버 / 하이라이트</a>
      </div>
    </div>

    <div class="card">
      <div class="section-title">🖼️ 포스터 · 사진 · 후기 · SNS</div>
      <div class="grid">
        <a class="btn naver" href="{links['naver_img']}" target="_blank" rel="noopener">포스터 / 이미지 검색</a>
        <a class="btn naver" href="{links['naver_blog']}" target="_blank" rel="noopener">네이버 블로그 후기</a>
        <a class="btn" href="{links['insta']}" target="_blank" rel="noopener">인스타그램 게시물 검색</a>
      </div>
    </div>

    <div class="card">
      <div class="section-title">📰 최신 뉴스 ({len(news_list)}건)</div>
      <ul>{news_html}</ul>
    </div>
  </div>
</body>
</html>"""
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(html)


if __name__ == "__main__":
    wiki = fetch_wiki_summary(QUERY)
    news = fetch_google_news(QUERY)
    build_html(QUERY, wiki, news)
    print(f"'{QUERY}' 페이지 생성 완료 (뉴스 {len(news)}건)")
