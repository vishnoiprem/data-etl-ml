import json, urllib.request, gzip, time

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"


def ct(u):
    for a in range(5):
        try:
            r = urllib.request.Request(u, headers={"User-Agent": UA})
            with urllib.request.urlopen(r, timeout=60) as x:
                b = x.read()
                if b[:2] == b"\x1f\x8b":
                    b = gzip.decompress(b)
                return json.loads(b)
        except Exception:
            time.sleep(3 * (a + 1))
    return {"statusCode": 999, "message": "fail"}


B = ("https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=699&period={y}"
     "&cmdCode=950510&flowCode=M&partner2Code=0&customsCode=C00&motCode=0&maxRecords=500")

# Key partners to test for the 2023 split claim (China 86.8%, India 0.9%)
PARTNERS = {
    156: "China", 699: "India (self/domestic mirror)", 764: "Thailand", 792: "Turkey",
    356: "Hong Kong", 458: "Malaysia", 702: "Singapore", 643: "Russia", 76: "Brazil",
    36: "Australia", 440: "Korea", 251: "France", 344: "Hong Kong (alt)", 484: "Mexico",
    578: "Norway", 616: "Poland", 620: "Portugal", 203: "Czechia", 300: "Greece",
    348: "Hungary", 372: "Ireland", 710: "South Africa", 818: "Egypt", 826: "UK",
    842: "USA", 704: "Vietnam", 682: "Saudi Arabia", 566: "Nigeria", 231: "Ethiopia",
    268: "Georgia", 528: "Netherlands", 554: "New Zealand", 792: "Turkiye",
    344: "HK", 804: "Ukraine", 76: "Brazil", 170: "Colombia", 191: "Croatia",
    208: "Denmark", 214: "Dominican Rep", 218: "Ecuador", 222: "El Salvador",
    233: "Estonia", 242: "Fiji", 246: "Finland", 258: "Faroe Is", 262: "Djibouti",
    266: "Cameroon", 270: "Cape Verde", 275: "Palau", 276: "Germany", 288: "Gambia",
    292: "Gibraltar", 320: "Grenada", 332: "Greenland", 352: "Iceland", 360: "Indonesia",
    364: "Iran", 368: "Iraq", 376: "Israel", 380: "Italy", 384: "Cote d'Ivoire",
    388: "Jamaica", 392: "Japan", 398: "Kazakhstan", 400: "Jordan", 404: "Kenya",
    408: "Korea DPR", 410: "Korea Rep", 414: "Kuwait", 417: "Kyrgyzstan", 418: "Laos",
    422: "Lebanon", 426: "Lesotho", 428: "Latvia", 430: "Lebanon (alt)", 434: "Libya",
    438: "Liechtenstein", 442: "Lithuania", 446: "Macao", 450: "Madagascar", 454: "Malawi",
    462: "Maldives", 466: "Mali", 470: "Malta", 474: "Martinique", 478: "Mauritania",
    480: "Mauritius", 484: "Mexico", 492: "Monaco", 496: "Mongolia", 498: "Moldova",
    499: "Montenegro", 500: "Montserrat", 504: "Morocco", 508: "Mozambique", 512: "Oman",
    516: "Namibia", 520: "Nauru", 524: "Nepal", 528: "Netherlands", 531: "Curacao",
    533: "Aruba", 534: "St Martin", 535: "Norfolk Is", 540: "New Caledonia", 548: "Vanuatu",
    558: "Nicaragua", 562: "Niger", 566: "Nigeria", 570: "Niue", 574: "Norfolk",
    580: "Northern Mariana", 583: "Micronesia", 584: "Marshall Is", 585: "Palau",
    586: "Pakistan", 591: "Panama", 598: "Papua New Guinea", 600: "Paraguay", 604: "Peru",
    608: "Philippines", 612: "Pitcairn", 616: "Poland", 620: "Portugal", 624: "Guinea-Bissau",
    626: "Timor-Leste", 630: "Puerto Rico", 634: "Qatar", 638: "Reunion", 642: "Romania",
    643: "Russia", 646: "Rwanda", 652: "Saint Barthelemy", 654: "Saint Helena",
    659: "Saint Kitts", 660: "Anguilla", 662: "Saint Lucia", 663: "Saint Martin",
    666: "Saint Pierre", 670: "Saint Vincent", 674: "San Marino", 678: "Sao Tome",
    682: "Saudi Arabia", 686: "Senegal", 688: "Serbia", 690: "Seychelles", 694: "Sierra Leone",
    702: "Singapore", 703: "Slovakia", 704: "Vietnam", 705: "Slovenia", 706: "Somalia",
    710: "South Africa", 716: "Zimbabwe", 724: "Spain", 728: "South Sudan", 729: "S Sudan",
    732: "Suriname", 740: "Suriname (alt)", 744: "Svalbard", 748: "Eswatini", 752: "Sweden",
    756: "Switzerland", 760: "Syria", 762: "Tajikistan", 764: "Thailand", 768: "Togo",
    772: "Tokelau", 776: "Tonga", 780: "Trinidad", 784: "UAE", 788: "Tunisia",
    792: "Turkey", 795: "Turkmenistan", 796: "Turks Is", 798: "Tuvalu", 800: "Uganda",
    804: "Ukraine", 807: "Macedonia", 818: "Egypt", 826: "UK", 831: "Guernsey",
    832: "Jersey", 833: "Isle of Man", 834: "Tanzania", 840: "USA", 842: "USA (alt)",
    850: "Uganda (alt)", 854: "Burkina Faso", 858: "Uruguay", 860: "Uzbekistan",
    862: "Venezuela", 876: "Wallis Futuna", 882: "Samoa", 887: "Yemen", 894: "Zambia",
}

for y in (2023,):
    wd = ct(B.format(y=y) + "&partnerCode=0")["data"][0]
    tw = wd["primaryValue"]
    print(f"WORLD {y}: USD {tw:,.0f}  qty {wd['qty']:,.0f}")
    rows = []
    for p in sorted(set(PARTNERS)):
        d = ct(B.format(y=y) + f"&partnerCode={p}")
        if d.get("data"):
            r = d["data"][0]
            if r["primaryValue"] and r["primaryValue"] > 0:
                rows.append((p, PARTNERS[p], r["qty"], r["primaryValue"]))
        time.sleep(0.35)
    rows.sort(key=lambda x: -x[3])
    print(f"\n{'partner':>8} {'name':<26} {'qty':>12} {'USD':>13} {'share%':>8}")
    for p, n, q, v in rows:
        print(f"{p:>8} {n:<26} {q:>12,.0f} {v:>13,.0f} {100*v/tw:>7.2f}%")
    print(f"\nENUMERATED sum: USD {sum(r[3] for r in rows):,.0f} = "
          f"{100*sum(r[3] for r in rows)/tw:.1f}% of world")
