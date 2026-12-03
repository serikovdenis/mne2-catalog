<?php
declare(strict_types=1);
header('Cache-Control: private, no-store, max-age=0');
header('X-Robots-Tag: noindex, nofollow, noarchive');
header('Referrer-Policy: no-referrer');
header('X-Content-Type-Options: nosniff');
header('X-Frame-Options: DENY');
header("Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' https://mne2.ru https://www.mne2.ru; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'");
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    header('Content-Type: application/json; charset=utf-8');
    $candidate = $_POST['key'] ?? '';
    if (!is_string($candidate) || strlen($candidate) !== 43 ||
        !hash_equals('1645233ebdf4954d34c3be6efb8ef27bad6c813642621821347582f2b688cefc', hash('sha256', $candidate))) {
        http_response_code(403);
        echo '{"error":"access_denied"}';
        exit;
    }
    $home = dirname(__DIR__, 4);
    $filename = $home . '/data/mne2-catalog-views-report-v1.json';
    if (!is_readable($filename)) {
        http_response_code(503);
        echo '{"error":"report_unavailable"}';
        exit;
    }
    readfile($filename);
    exit;
}
if (!in_array($_SERVER['REQUEST_METHOD'], ['GET','HEAD'], true)) {
    header('Allow: GET, HEAD, POST'); http_response_code(405); exit;
}
header('Content-Type: text/html; charset=utf-8');
?>
<!doctype html><html lang="ru"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex,nofollow,noarchive"><title>Статистика каталога · МНЕ2</title>
<link rel="stylesheet" href="./report.css?v=1"><script src="./report.js?v=1" defer></script></head>
<body><header><div class="top"><b class="brand">МНЕ2</b><span>Статистика каталога</span></div></header>
<main><div id="state" role="status">Для просмотра откройте личную ссылку.</div>
<section id="report" hidden><div class="intro"><div><h1>Просмотры товаров</h1><p id="period"></p></div><div class="stamp" id="stamp"></div></div>
<div class="numbers"><div><span>Всего просмотров</span><strong id="total"></strong></div><div><span>Товаров с просмотрами</span><strong id="active"></strong></div></div>
<div class="filters"><label>Поиск по названию или артикулу<input id="search" type="search" placeholder="Например, HJD-S05"></label>
<label>Производитель<select id="brand"><option value="">Все производители</option></select></label></div>
<div class="tablehead"><span id="results"></span><span>Просмотры ↓</span></div>
<ol id="products"></ol><button id="more" type="button" hidden>Показать ещё</button><p id="empty" hidden>Товары не найдены.</p>
<p class="method">Учитываются открытия карточек на mne2.ru. Известные роботы исключены. Обновление каждый час.</p>
</section></main></body></html>
