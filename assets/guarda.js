"use strict";
// Camada extra contra automação: navegador controlado por Selenium/Puppeteer/Playwright não recebe a loja.
// O bloqueio principal fica no servidor (.htaccess) e no robots.txt; isto só pega quem roda o JavaScript.
(() => {
  const ua = navigator.userAgent;
  const buscador = /Googlebot|bingbot|DuckDuckBot|YandexBot|Baiduspider/i.test(ua);
  const automacao = navigator.webdriver === true || /HeadlessChrome|PhantomJS|Puppeteer|Playwright|Selenium/i.test(ua);
  if (!automacao || buscador) return;
  window.stop();
  document.documentElement.innerHTML =
    '<head><meta charset="utf-8"><title>Acesso bloqueado</title></head>' +
    '<body style="margin:0;min-height:100vh;display:grid;place-items:center;background:#0c0a10;color:#f7f6fa;font:16px Arial,sans-serif">' +
    "<p>Acesso automatizado não é permitido.</p></body>";
})();
