"""Static parity with the original S8K2 page. No browser or private inputs."""
import hashlib
import re
from pathlib import Path

def test_page():
    html = Path(__file__).with_name('大表独立判断_大白话版.html').read_text()
    assert "default-src 'none'" in html and "connect-src 'none'" in html
    assert "moduleId='S8K2'" in html and 'version,reviewer,order,card,swapped,choice' in html
    assert not re.search(r'\d\d_\d\d|金标|标准答案|模型|Astra|GPT|Gemini|底稿|交卷|原表|提交|明显错|荒唐|应该选|proposal|keymap|://|//|www\.|fetch\(|XMLHttpRequest|WebSocket|sendBeacon|@import|\burl\(', html, re.I)
    for start, end, digest in [
        ('const bank=', '\n', '87b65baafa4c205b51ef40686fd08d91c1ff5e0fca0551a1d37a499327808099'),
        ('function order', 'const key=', 'f4930e55e7112d85c56107d3fcc03fc224262e80767c94c7972f97bc96c35db4'),
        ("el('download').onclick", '\n', '23f4660b58730a10c17431287c53b784d8c5c57c76e439c6cdee2d457370c465'),
    ]:
        section = html.split(start)[1].split(end)[0]
        assert hashlib.sha256(section.encode()).hexdigest() == digest

if __name__ == '__main__':
    test_page()
    print('PASS S8K2')
