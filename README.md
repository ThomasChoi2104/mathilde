<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>UK Policy Tracker</title><link rel="stylesheet" href="/static/style.css"></head>
<body><main><header><span class="eyebrow">PUBLIC PARLIAMENTARY INTELLIGENCE</span><h1>Track a UK policy topic</h1><p>Search bills, their latest stages, written questions, ministerial statements, Hansard, and the people involved.</p></header>
<form id="search"><input id="topic" name="topic" placeholder="Search a topic, e.g. social housing" minlength="2" maxlength="120" required><button type="submit">Search Parliament</button><button id="showLatest" class="secondary" type="button">Latest activity</button></form>
<section id="latest" hidden><div class="latest-head"><div><span class="eyebrow">LATEST ACTIVITY</span><h2>What Parliament is discussing</h2></div><button id="refreshLatest" type="button">Refresh</button></div><div id="latestStatus"></div><div id="topicChips"></div><div id="latestGrid"></div></section>
<div id="status" role="status"></div><section id="summary" hidden></section><nav id="tabs" hidden></nav><section id="results"></section>
</main><footer>Official source links are included for verification. LinkedIn results are searches, never guessed profiles.</footer>
<script src="/static/app.js"></script></body></html>
