#set page(
  paper: "a4",
  margin: (x: 2.5cm, y: 2.6cm),
  fill: white,
)

#let p1 = "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Sed do eiusmod tempor incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat. Duis aute irure dolor in reprehenderit in voluptate velit esse cillum dolore eu fugiat nulla pariatur. Excepteur sint occaecat cupidatat non proident, sunt in culpa qui officia deserunt mollit anim id est laborum."

#let p2 = "Curabitur pretium tincidunt lacus. Nulla gravida orci a odio. Nullam varius, turpis et commodo pharetra, est eros bibendum elit, nec luctus magna felis sollicitudin mauris. Integer in mauris eu nibh euismod gravida. Duis ac tellus et risus vulputate vehicula. Donec lobortis risus a elit. Etiam tempor. Ut ullamcorper, ligula eu tempor congue, eros est euismod turpis, id tincidunt sapien risus a quam. Maecenas fermentum consequat mi."

#let p3 = "Donec fermentum. Pellentesque malesuada nulla a mi. Duis sapien sem, aliquet nec, commodo eget, consequat quis, neque. Aliquam faucibus, elit ut dictum aliquet, felis nisl adipiscing sapien, sed malesuada diam lacus eget erat. Cras mollis scelerisque nunc. Nullam arcu. Aliquam consequat. Curabitur augue lorem, dapibus quis, laoreet et, pretium ac, nisi. Aenean magna nisl, mollis quis, molestie eu, feugiat in, orci."

#let p4 = "Praesent dapibus, neque id cursus faucibus, tortor neque egestas augue, eu vulputate magna eros eu erat. Aliquam erat volutpat. Nam dui mi, tincidunt quis, accumsan porttitor, facilisis luctus, metus. Phasellus ultrices nulla quis nibh. Quisque a lectus. Donec consectetuer ligula vulputate sem tristique cursus. Nam nulla quam, gravida non, commodo a, sodales sit amet, nisi."

#let p5 = "Pellentesque fermentum dolor. Aliquam quam lectus, facilisis auctor, ultrices ut, elementum vulputate, nunc. Sed adipiscing ornare risus. Morbi est est, blandit sit amet, sagittis vel, euismod vel, velit. Pellentesque egestas sem. Suspendisse commodo ullamcorper magna. Fusce lacinia arcu et nulla. Nulla vitae mauris non felis mollis faucibus."

#let p6 = "Vestibulum volutpat, lacus a ultrices sagittis, mi neque euismod dui, eu pulvinar nunc sapien ornare nisl. Phasellus pede arcu, dapibus eu, fermentum et, dapibus sed, urna. Morbi interdum mollis sapien. Sed ac risus. Phasellus lacinia, magna a ullamcorper laoreet, lectus arcu pulvinar risus, vitae facilisis libero dolor a purus."

#let make_page(code, desc, font_name, size_val, lead_val, para_val, track_val, body) = {
  set page(
    header: align(right)[
      #set text(font: "Arial", size: 8pt, fill: luma(110), tracking: 0pt)
      #code | #desc
    ],
  )
  set text(font: font_name, size: size_val, fill: black, tracking: track_val)
  set par(justify: true, leading: lead_val, spacing: para_val)
  body
}

// === SAYFA S01: Temel Referans (12 pt Serif, Normal Aralık) ===
#make_page("S01", "Times New Roman | 12 pt | Normal Aralık (Pilot)", "Times New Roman", 12pt, 0.78em, 1.25em, 0pt)[
  #p1

  #p2

  #p3

  #p4

  #p5
]

#pagebreak()

// === SAYFA S02: Küçük Punto (9 pt Serif, Normal Aralık) ===
#make_page("S02", "Times New Roman | 9 pt | Küçük Punto", "Times New Roman", 9pt, 0.72em, 1.15em, 0pt)[
  #p1

  #p2

  #p3

  #p4

  #p5

  #p6

  #p1

  #p2
]

#pagebreak()

// === SAYFA S03: Büyük Punto (15 pt Serif, Normal Aralık) ===
#make_page("S03", "Times New Roman | 15 pt | Büyük Punto", "Times New Roman", 15pt, 0.80em, 1.25em, 0pt)[
  #p1

  #p2

  #p3
]

#pagebreak()

// === SAYFA S04: Sıkışık Satır ve Harf Aralığı (11 pt Serif) ===
#make_page("S04", "Times New Roman | 11 pt | Sıkışık Satır & Harf Aralığı", "Times New Roman", 11pt, 0.32em, 0.70em, -0.35pt)[
  #p1

  #p2

  #p3

  #p4

  #p5

  #p6

  #p1
]

#pagebreak()

// === SAYFA S05: Geniş / Ferah Aralık (12 pt Serif) ===
#make_page("S05", "Times New Roman | 12 pt | Geniş Satır & Harf Aralığı", "Times New Roman", 12pt, 1.55em, 2.0em, 0.7pt)[
  #p1

  #p2

  #p3
]

#pagebreak()

// === SAYFA S06: Sans-Serif Standart (11 pt Arial, Normal Aralık) ===
#make_page("S06", "Arial | 11 pt | Sans-Serif Normal Aralık", "Arial", 11pt, 0.78em, 1.25em, 0pt)[
  #p1

  #p2

  #p3

  #p4

  #p5
]

#pagebreak()

// === SAYFA S07: Sans-Serif Küçük ve Sıkışık (9.5 pt Arial) ===
#make_page("S07", "Arial | 9.5 pt | Sans-Serif Küçük ve Sıkışık", "Arial", 9.5pt, 0.34em, 0.68em, -0.25pt)[
  #p1

  #p2

  #p3

  #p4

  #p5

  #p6

  #p1

  #p2
]

#pagebreak()

// === SAYFA S08: İtalik ve İnce Vuruş Ağırlıklı (11 pt Georgia) ===
#make_page("S08", "Georgia | 11 pt | İtalik Ağırlıklı Serif", "Georgia", 11pt, 0.78em, 1.20em, 0pt)[
  #emph[#p1]

  #p2

  #emph[#p3]

  #p4

  #emph[#p5]
]

#pagebreak()

// === SAYFA S09: Kalın Başlıklar ve Yoğun Bloklar (11 pt Cambria) ===
#make_page("S09", "Cambria | 11 pt | Kalın Alt Başlık + Yoğun Metin", "Cambria", 11pt, 0.55em, 0.95em, 0pt)[
  #strong[1. Lorem Ipsum Dolor Sit Amet]

  #p1

  #p2

  #strong[2. Curabitur Pretium Tincidunt Lacus]

  #p3

  #p4

  #strong[3. Pellentesque Fermentum Dolor]

  #p5

  #p6
]

#pagebreak()

// === SAYFA S10: Karma Punto ve Yazı Tipi (9 pt + 11 pt + 14 pt) ===
#make_page("S10", "Karma | 9 pt Serif + 11 pt Sans-Serif + 14 pt Georgia", "Times New Roman", 11pt, 0.75em, 1.15em, 0pt)[
  #{
    set text(font: "Times New Roman", size: 9pt)
    set par(leading: 0.65em)
    p1
    parbreak()
    p2
  }

  #v(0.8em)

  #{
    set text(font: "Arial", size: 11pt)
    set par(leading: 0.75em)
    p3
    parbreak()
    p4
  }

  #v(0.8em)

  #{
    set text(font: "Georgia", size: 14pt)
    set par(leading: 0.80em)
    p5
  }
]
