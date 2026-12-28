# Cloud Review fonts

The review app serves [typography.css](typography.css) and the four WOFF2
files locally. The agreement report embeds the same styles, fonts and
[licence](OFL.txt) in its HTML. Neither needs an internet connection or
an installed font.

| Family | Use | Original Google Fonts Latin file |
| --- | --- | --- |
| Prata | Title, headings and punctuation in numeric cells | [Regular, v22](https://fonts.gstatic.com/s/prata/v22/6xKhdSpbNNCT-sWPCm7bLnwI.woff2) |
| DM Sans | Body text, row labels and controls | [Variable, v17](https://fonts.gstatic.com/s/dmsans/v17/rP2Yp2ywxg089UriI5-g4vlH9VoD8Cmcqbu0-K6z9mXg.woff2) |
| DM Mono | Code, shortcuts, column headings and technical labels | [Regular, v16](https://fonts.gstatic.com/s/dmmono/v16/aFTU7PB1QTsUX8KYthqQBK6PYK0.woff2) |

The three original files are unmodified. The copyright notices and shared
SIL Open Font License 1.1 cover these files and the derived digits below.

## Table figures

The supplied Prata has proportional digits and no tabular figure feature.
[build_digits.py](build_digits.py) creates `prata-digits.woff2` under the
family name **Prata Table Digits**. It centres each of the ten original
outlines in the width of the widest digit. CSS limits this face to 0–9
in table cells. The numbers remain plain text, so copying a value works
as before. Decimal points line up in right-aligned columns with matching
precision.

Only maintainers updating Prata need to rebuild the digits. From
`COMP1252-MP`, in an environment with FontTools 4.65.0 and Brotli 1.2.1,
run the following command.

```bash
python -B Solutions/cloud_fonts/build_digits.py
```

Check the result in both views with the network disabled. For example,
`11.11%` and `88.88%` should occupy the same width in a table cell.
