from datetime import datetime
from html import escape
from src.optimizer import METHODOLOGY


def build_stayopt_html_report(hotel_type, model_label, assumptions, summary_df, monthly_df, insight_html):
    assumptions_html = ''.join(f'<li>{escape(str(k))}: {escape(str(v))}</li>' for k,v in assumptions.items())
    return f'''<!DOCTYPE html><html lang="ko"><meta charset="utf-8">
<title>StayOpt 시나리오 검증 리포트</title>
<style>body{{font-family:sans-serif;max-width:1200px;margin:36px auto;line-height:1.6}}table{{border-collapse:collapse;font-size:12px}}td,th{{border:1px solid #ddd;padding:8px}}pre{{white-space:pre-wrap;background:#f0fdfa;padding:20px}}</style>
<h1>StayOpt — 연박 객실 재고 시나리오</h1>
<p>{escape(hotel_type)} / {escape(model_label)} / {datetime.now():%Y-%m-%d %H:%M}</p>
<p>{escape(insight_html)}</p><h2>입력 가정</h2><ul>{assumptions_html}</ul>
<h2>관측값·추정값·한계</h2><pre>{escape(METHODOLOGY)}</pre>
<h2>동일한 예측 위험 상한의 정책별 추정 성과</h2>{summary_df.round(3).to_html(index=False)}
<h2>마지막 체크아웃까지 집계한 월별 추정 공헌이익</h2>{monthly_df.round(2).to_html(index=False)}</html>'''
