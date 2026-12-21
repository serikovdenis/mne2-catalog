<?php
declare(strict_types=1);
header('Cache-Control: private, no-store, max-age=0');
header('X-Robots-Tag: noindex, nofollow, noarchive');
header('Referrer-Policy: no-referrer');
header('X-Content-Type-Options: nosniff');
header('X-Frame-Options: DENY');
header("Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' https://mne2.ru https://www.mne2.ru; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'");
const PASSWORD_HASH = '$2y$11$5248be09bd941b850f297OcT4AHFWUUkLnDWSnlyt91m3GKvfxnUu';
const COOKIE_NAME = '__Secure-MNE2Report';
const COOKIE_PATH = '/catalog/statistika/';
const MONTH = 2592000;

function failRequest(int $status): void {
    http_response_code($status);
    echo '{"error":"request_failed"}';
    exit;
}

function sessionCookie(string $value, int $seconds): void {
    header('Set-Cookie: ' . COOKIE_NAME . '=' . $value . '; Path=' . COOKIE_PATH
        . '; Max-Age=' . $seconds . '; Secure; HttpOnly; SameSite=Strict');
}

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    header('Content-Type: application/json; charset=utf-8');
    if (isset($_SERVER['HTTP_ORIGIN']) && $_SERVER['HTTP_ORIGIN'] !== 'https://mne2.ru') {
        failRequest(403);
    }
    $home = dirname(__DIR__, 4);
    $action = $_POST['action'] ?? 'report';
    $token = $_COOKIE[COOKIE_NAME] ?? '';
    $login = $action === 'login';
    if ($login) {
        $password = $_POST['password'] ?? '';
        if (!is_string($password) || strlen($password) > 72 || !password_verify($password, PASSWORD_HASH)) {
            failRequest(403);
        }
    } elseif (!is_string($token) || !preg_match('/^[a-f0-9]{64}$/D', $token)) {
        failRequest(401);
    }

    $dir = $home . '/data/mne2-owner-sessions';
    if (!is_dir($dir) && !@mkdir($dir, 0700) && !is_dir($dir)) {
        failRequest(503);
    }
    if ($login) {
        $token = bin2hex(random_bytes(32));
    }
    $file = $dir . '/' . hash('sha256', PASSWORD_HASH . $token);
    if ($action === 'logout') {
        if (is_file($file) && !unlink($file)) failRequest(503);
        sessionCookie('', 0);
        echo '{}';
        exit;
    }
    if ($login) {
        foreach (glob($dir . '/*') as $old) {
            if (is_file($old) && filemtime($old) < time() - MONTH) @unlink($old);
        }
        if (file_put_contents($file, (string)(time() + MONTH), LOCK_EX) === false) failRequest(503);
        sessionCookie($token, MONTH);
    } elseif (!is_file($file) || (int)file_get_contents($file) <= time()) {
        sessionCookie('', 0);
        failRequest(401);
    }
    if (($_POST['view'] ?? '') === 'factories') {
        echo '[["Microtec","sales@szmicrotec.com","","","https://www.heatpress.cn"],["Xinhong","sales@xheatpress.com","+8615345081085","w","https://www.xheatpress.com"],["Fulei","jackie@fuleiunion.com","","","https://www.fuleiunion.com"],["J.Trans","best@bestsub.net","+8613147045331","w","https://jtranspress.com/contact-us.html"],["Vicsign","sales@vicsign.com","+8675582689203","","https://vicsign.com/contact-us/"],["Craft Express","info@craftexpress.com","+8613147045331","w","https://www.craftexpress.com/contactus"],["Otter / OtterPro","info@otterdtf.com","+8619128221262","w","https://www.otterdtf.com/contact-us.html"],["BestSub / OtterUltra","best@bestsub.net","+8613147045331","w","https://www.bestsub.com/contact-us.html"],["Lotus","order@lotustransfers.com","","","https://lotuspress.it/contact/"],["Silhouette","sales@silhouetteamerica.com","","","https://www.silhouetteamerica.com"],["Sawgrass","","","","https://www.sawgrassink.com/find-a-dealer/"],["Epson","","","","https://www.epson.eu/en_EU/contactus"],["OKI","","","","https://www.oki.com/eu/printing/about-us/corporate-information/oki-offices-in-emea/"],["Siser","info@siser.it","","","https://www.siser.com/contact/"],["Makeblock","service@makeblock.com","","","https://www.makeblock.com/pages/contact-us"],["JiangChuan / JC Heat Press","sales@asia-print.com","+8613078803974","","https://www.jcheatpress.com/inquiry"],["SH Heat Press / Shenghua","sales@dgthj.com","+8615019970410","","https://www.sh-heatpress.com/contact.asp"],["HB Heat Press / HeatTech","info@hbheatpress.com","+8613424008477","w","https://hbheatpress.com/contact-us.html"],["HJD","sales29@hengjinding.com","+8618560666225","","https://www.hjdprinter.com/contact-us/"],["FreeSub / Sunmeta","admin@sunmeta.com","+8613735780246","","https://www.freesub.com/contact/"],["Gaoshang","info@heatpressfactory.com","+8676986866158","","https://heatpressfactory.com/contact/"],["Colorful","info@dcheatpress.com","+8618029178019","w","https://www.dcsbheatpress.com/contactus.html"],["MECOLOUR","mecolour@mecolour.com","+8618001836806","w","https://www.mecolour.com/contact-us/"],["Taile","taileanna288@gmail.com","+8613738991983","w","https://www.tlheatpress.com/contact-us/"],["SinoColor","sales@sinocolordg.com","","","https://www.sinocolordg.com/contact-us"],["FUNSUN","tina@funsunsign.com","","","https://www.funsunsign.com/contact.html"]]';
        exit;
    }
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
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex,nofollow,noarchive"><title>Статистика каталога · МНЕ2</title>
<link rel="stylesheet" href="/style.css"><link rel="stylesheet" href="/main-overrides.css?v=110"><link rel="stylesheet" href="./chrome.css?v=1"><link rel="stylesheet" href="/mobile-header-fix-b22f6d2f018f.css"><script defer src="/mobile-header-fix-c267f799294b.js"></script><link rel="stylesheet" href="./report.css?v=5"><script src="./report.js?v=5" defer></script></head>
<body><header class="topbar"><div class="container topbar-inner"><a class="brand" href="/"><span class="header-logo-image"><img src="/mne2-logo.svg" alt="mne2.ru"></span><span><strong>Оборудование из Китая</strong><small>Поставка под заказ по договору</small></span></a><div class="country-route"><span class="flag-cn">★</span><span class="route-mid"><b>КИТАЙ</b><span>→</span><b>РОССИЯ</b></span><span class="flag-ru"><i></i><i></i><i></i></span></div><a class="header-avito-catalog" href="https://mne2.ru/catalog/">КАТАЛОГ</a><a class="header-avito-catalog" href="/photo-search/" aria-label="Поиск товаров по фотографии">ПОИСК ПО ФОТО</a><div class="top-phone"><span class="phone-copy"><a href="tel:+78003336099">8 (800) 333-60-99</a><span class="phone-caption">Звонок по России БЕСПЛАТНО</span><a class="mobile-scroll-catalog" href="https://mne2.ru/catalog/">КАТАЛОГ</a></span></div></div></header>
<main><div id="state" role="status">Загружаем статистику…</div>
<form id="login" method="post" hidden>
<h1>Статистика каталога</h1>
<input type="text" name="username" autocomplete="username" value="MNE2" hidden>
<label for="password">Пароль</label>
<input id="password" name="password" type="password" autocomplete="current-password" required maxlength="72">
<button type="submit">Войти</button>
<p>На этом устройстве вход сохранится на 30 дней.</p>
</form>
<div id="ownerNav" hidden><a id="switchView" href="?factories">Контакты фабрик</a><button id="logout" type="button">Выйти</button></div><section id="directory" hidden><h1>Контакты фабрик</h1><input type="search" id="lookup" placeholder="Бренд, почта или телефон" aria-label="Поиск контактов"><p id="found" role="status"></p><div id="cards"></div></section><section id="report" hidden><div class="intro"><div><h1>Просмотры товаров</h1><p id="period"></p></div><div class="stamp" id="stamp"></div></div>
<div class="numbers"><div><span>Всего просмотров</span><strong id="total"></strong></div><div><span>Товаров с просмотрами</span><strong id="active"></strong></div></div>
<section id="daily" hidden aria-labelledby="daily-title">
<h2 id="daily-title">Просмотры по дням</h2><p>Все товары за последние 90 дней. Сегодняшний день показан на момент обновления, по Москве.</p>
<svg id="daily-chart" viewBox="0 0 720 130" preserveAspectRatio="none" aria-hidden="true"></svg>
<div id="daily-axis"></div><details><summary>Посмотреть значения по дням</summary>
<table><thead><tr><th scope="col">Дата</th><th scope="col">Просмотры</th></tr></thead><tbody id="daily-rows"></tbody></table></details></section>
<div id="ranking-period">
<label for="day">Просмотры товаров</label>
<select id="day"><option value="">За всё время</option></select>
<span id="day-total" role="status"></span>
</div>
<div class="filters"><label>Поиск по названию или артикулу<input id="search" type="search" placeholder="Например, HJD-S05"></label>
<label>Производитель<select id="brand"><option value="">Все производители</option></select></label></div>
<div class="tablehead"><span id="results"></span><span>Просмотры ↓</span></div>
<ol id="products"></ol><button id="more" type="button" hidden>Показать ещё</button><p id="empty" hidden>Товары не найдены.</p>
<p class="method">Учитываются открытия карточек на mne2.ru. Известные роботы исключены. Время последнего обновления указано вверху страницы.</p>
</section></main><footer id="mne2-shared-footer" class="site-footer"><div class="container"><div class="footer-payment-row"><div class="payment-methods"><strong>Способы оплаты</strong><div class="payment-icons" aria-label="Способы оплаты">
<span class="pay-icon" title="МИР"><svg viewBox="0 0 70 24" role="img" aria-label="МИР"><text x="35" y="17" text-anchor="middle" font-size="16" font-weight="800">МИР</text></svg></span>
<span class="pay-icon" title="Visa"><svg viewBox="0 0 70 24" role="img" aria-label="Visa"><text x="35" y="17" text-anchor="middle" font-size="16" font-weight="800">VISA</text></svg></span>
<span class="pay-icon" title="Mastercard"><svg viewBox="0 0 70 24" role="img" aria-label="Mastercard"><circle cx="29" cy="12" r="8" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="41" cy="12" r="8" fill="none" stroke="currentColor" stroke-width="2"/></svg></span>
<span class="pay-icon" title="UnionPay"><svg viewBox="0 0 70 24" role="img" aria-label="UnionPay"><text x="35" y="16" text-anchor="middle" font-size="11" font-weight="800">UnionPay</text></svg></span>
<span class="pay-icon" title="Оплата по QR-коду"><svg viewBox="0 0 70 24" role="img" aria-label="QR-код"><path d="M7 4h6v6H7zm2 2v2h2V6zm8-2h6v6h-6zm2 2v2h2V6zM7 14h6v6H7zm2 2v2h2v-2zm8-2h2v2h-2zm4 0h2v6h-2zm-4 4h2v2h-2z" fill="currentColor"/><text x="47" y="16" text-anchor="middle" font-size="11" font-weight="700">QR</text></svg></span>
<span class="pay-icon" title="Оплата на расчётный счёт"><svg viewBox="0 0 70 24" role="img" aria-label="Расчётный счёт"><path d="M8 9h20L18 4 8 9zm2 2v7m5-7v7m6-7v7m5-7v7M7 20h22" fill="none" stroke="currentColor" stroke-width="1.6"/><text x="49" y="16" text-anchor="middle" font-size="10" font-weight="700">СЧЁТ</text></svg></span>
<span class="pay-icon" title="Наличные"><svg viewBox="0 0 70 24" role="img" aria-label="Наличные"><g transform="translate(-3.32925 0.00000) scale(1)"><rect x="7" y="5" width="25" height="14" rx="2" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="19.5" cy="12" r="4" fill="none" stroke="currentColor" stroke-width="1.4"/></g><path fill="currentColor" d="M36.671 8.719H38.363V11.22H40.859V8.719H42.551V15.281H40.859V12.499H38.363V15.281H36.671ZM48.184 14.085H45.539L45.121 15.281H43.421L45.851 8.719H47.868L50.298 15.281H48.598ZM45.961 12.868H47.758L46.862 10.258ZM50.755 15.281V14.002Q51.871 13.879 52.096 13.151Q52.32 12.424 52.32 9.959V8.719H56.991V15.281H55.299V9.998H54.012V10.398Q54.012 12.806 53.585 13.92Q53.159 15.034 50.755 15.281ZM58.736 13.58H60.318V15.281H58.736ZM64.194 9.946V11.427H64.356Q64.848 11.427 65.117 11.253Q65.385 11.079 65.385 10.684Q65.385 10.288 65.117 10.117Q64.848 9.946 64.356 9.946ZM62.502 8.719H64.536Q65.789 8.719 66.459 9.188Q67.129 9.656 67.129 10.684Q67.129 11.712 66.459 12.182Q65.789 12.653 64.536 12.653H64.194V13.277H66.079V14.283H64.194V15.281H62.502V14.283H61.517V13.277H62.502V12.653H61.517V11.427H62.502Z"/></svg></span>
<span class="pay-icon" title="Цифровой рубль"><svg viewBox="0 0 70 24" role="img" aria-label="Цифровой рубль"><g transform="translate(-2.46163 -0.37440) scale(0.048)"><path fill="currentColor" d="M383.2,131.9c-33.6-33.6-78.3-52.1-125.9-52.1s-92.2,18.5-125.9,52.1c-33.6,33.6-52.1,78.3-52.1,125.9 c0,47.5,18.5,92.2,52.1,125.9c33.6,33.6,78.3,52.1,125.9,52.1s92.2-18.5,125.9-52.1c33.6-33.6,52.1-78.3,52.1-125.9 C435.3,210.2,416.8,165.5,383.2,131.9z M167.4,127.9v113.7h-67.2C105,194.5,130.5,153.5,167.4,127.9z M167.4,306.4H107 c-3.4-10.4-5.7-21.2-6.8-32.4h67.2V306.4z M121.7,338.9h45.7v48.8C148.9,374.9,133.3,358.2,121.7,338.9z M257.3,415.7 c-20.3,0-39.7-3.8-57.5-10.8v-66.1h73.8v-32.4h-73.8V274l43.7,0.1c72.1,0,102.9-36.9,102.9-81.7c0-43.3-25.2-81-102.9-81l-46.6,0.4 c18.6-7.7,39-11.9,60.3-11.9c87.2,0,158,70.7,158,158S344.6,415.7,257.3,415.7z M199.9,241.6v-97.3l45.7-0.3 c44.5,0,64.1,18.3,64.1,49.6c0,31.6-22.4,48.1-66.9,48.1L199.9,241.6z"/></g><path fill="currentColor" d="M31.337 14.575H25.633V8.014H27.325V13.296H29.821V8.014H31.513V13.296H32.616V15.986H31.337ZM39.862 8.014V14.575H38.258V10.075L35.872 14.575H33.982V8.014H35.586V12.514L37.973 8.014ZM42.886 11.231Q42.886 11.89 43.226 12.185Q43.567 12.479 44.305 12.541V9.917Q43.567 9.979 43.226 10.275Q42.886 10.572 42.886 11.231ZM47.416 11.231Q47.416 10.572 47.076 10.275Q46.735 9.979 45.997 9.917V12.541Q46.735 12.479 47.076 12.185Q47.416 11.89 47.416 11.231ZM44.305 8.014H45.997V8.665Q47.61 8.796 48.385 9.398Q49.161 10 49.161 11.231Q49.161 12.461 48.385 13.061Q47.61 13.661 45.997 13.793V14.575H44.305V13.793Q42.692 13.661 41.915 13.061Q41.137 12.461 41.137 11.231Q41.137 10 41.915 9.398Q42.692 8.796 44.305 8.665ZM50.44 8.014H53.248Q54.5 8.014 55.171 8.57Q55.841 9.126 55.841 10.154Q55.841 11.187 55.171 11.743Q54.5 12.299 53.248 12.299H52.132V14.575H50.44ZM52.132 9.24V11.073H53.068Q53.56 11.073 53.828 10.833Q54.096 10.594 54.096 10.154Q54.096 9.715 53.828 9.478Q53.56 9.24 53.068 9.24ZM57.128 12.875H58.71V14.575H57.128ZM65.72 9.24V10.721H65.882Q66.374 10.721 66.643 10.548Q66.911 10.374 66.911 9.979Q66.911 9.583 66.643 9.412Q66.374 9.24 65.882 9.24ZM64.028 8.014H66.062Q67.315 8.014 67.985 8.482Q68.655 8.95 68.655 9.979Q68.655 11.007 67.985 11.477Q67.315 11.947 66.062 11.947H65.72V12.571H67.605V13.578H65.72V14.575H64.028V13.578H63.043V12.571H64.028V11.947H63.043V10.721H64.028Z"/></svg></span>
</div></div><div class="footer-contact footer-phone-only"><span>Звонок по России БЕСПЛАТНО</span><a href="tel:+78003336099">8 (800) 333-60-99</a></div></div></div><link rel="stylesheet" href="/footer-edge.css?v=1"><script defer src="/footer-edge.js?v=1"></script></footer></body></html>
