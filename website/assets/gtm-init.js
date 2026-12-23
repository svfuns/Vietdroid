'use strict';

window.dataLayer = window.dataLayer || [];
window.dataLayer.push({ 'gtm.start': new Date().getTime(), event: 'gtm.js' });

function gtag() {
  window.dataLayer.push(arguments);
}
window.gtag = gtag;
gtag('js', new Date());

document.addEventListener('DOMContentLoaded', function () {
  document.querySelectorAll('a[download]').forEach(function (link) {
    link.addEventListener('click', function () {
      window.dataLayer.push({
        event: 'vietdroid_download_click',
        download_file: link.getAttribute('href') || ''
      });
    });
  });
});
