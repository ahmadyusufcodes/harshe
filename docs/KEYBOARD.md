# Harshe keyboard

A QWERTY-based layout with three layers. Letters keep their Boko key where one
exists; **Shift** gives the "marked" partner of a letter or the long vowel;
**Alt (Option)** gives the palatalized/ejective-labialized series and the tone
marks.

## Layer 1 — base (unshifted)

```
┌───┬───┬───┬───┬───┬───┬───┬───┬───┬───┐
│   │ w │ e │ r │ t │ y │ u │ i │ o │ p │
├───┼───┼───┼───┼───┼───┼───┼───┼───┼───┤
│ a │ s │ d │ f │ g │ h │ j │ k │ l │   │
├───┼───┼───┼───┼───┼───┼───┼───┼───┼───┤
│   │   │ c │   │ b │ n │ m │   │   │   │
└───┴───┴───┴───┴───┴───┴───┴───┴───┴───┘
```

## Layer 2 — Shift

```
┌────┬────┬────┬────┬────┬────┬────┬────┬────┬────┐
│    │ kw │ ee │ ɽ  │ ts │ ʔy │ uu │ ii │ oo │    │
├────┼────┼────┼────┼────┼────┼────┼────┼────┼────┤
│ aa │ sh │ ɗ  │    │ gw │ ʔ  │    │ ƙ  │    │    │
├────┼────┼────┼────┼────┼────┼────┼────┼────┼────┤
│    │    │    │    │ ɓ  │    │    │    │    │    │
└────┴────┴────┴────┴────┴────┴────┴────┴────┴────┘
```

## Layer 3 — Alt (Option)

```
Alt+w  ƙw        Alt+k  ky        Alt+/  tone High   (rising mark)
Alt+y  ƙy        Alt+g  gy        Alt+-  tone Low    (level mark)
                                 Alt+\  tone Falling (falling mark)
```

The tone keys are mnemonic: `/` rises (High), `-` is level (Low), `\` falls
(Falling) — the same shapes as the tone marks themselves.

## Full character table

| Harshe | Keys | Harshe | Keys |
|---|---|---|---|
| a | `a` | aa | `Shift+a` |
| e | `e` | ee | `Shift+e` |
| i | `i` | ii | `Shift+i` |
| o | `o` | oo | `Shift+o` |
| u | `u` | uu | `Shift+u` |
| ʔ | `Shift+h` | b | `b` |
| ɓ | `Shift+b` | c | `c` |
| d | `d` | ɗ | `Shift+d` |
| f | `f` | g | `g` |
| gw | `Shift+g` | gy | `Alt+g` |
| h | `h` | j | `j` |
| k | `k` | kw | `Shift+w` |
| ky | `Alt+k` | ƙ | `Shift+k` |
| ƙw | `Alt+w` | ƙy | `Alt+y` |
| l | `l` | m | `m` |
| n | `n` | p | `p` |
| r | `r` | ɽ | `Shift+r` |
| s | `s` | sh | `Shift+s` |
| t | `t` | ts | `Shift+t` |
| w | `w` | y | `y` |
| ʔy | `Shift+y` | z | `z` |
| tone H | `Alt+/` | tone L | `Alt+-` |
| tone F | `Alt+\` | | |

A machine-readable version is in `dist/harshe-keyboard.json`.
