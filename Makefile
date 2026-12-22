.PHONY: font test figures keyboard demo all play lab

PY = .venv/bin/python

font:
	$(PY) tools/build_font.py

test: font
	$(PY) -m pytest tests -q

figures: font
	$(PY) tools/render_preview.py docs/images/alphabet.png
	$(PY) tools/make_figures.py

keyboard:
	$(PY) tools/make_keyboard.py

demo: font
	"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
		--headless --disable-gpu --hide-scrollbars --window-size=1100,1000 \
		--virtual-time-budget=4000 --screenshot=docs/images/demo.png \
		"file://$$(pwd)/docs/demo.html"

all: font test figures keyboard

play:
	.voice/bin/python tools/playground.py

lab:
	.voice/bin/python tools/playground.py 8766
