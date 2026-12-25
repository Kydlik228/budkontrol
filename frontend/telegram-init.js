if (location.hash.includes('tgWebAppData=')) {
  const sdk = document.createElement('script');
  sdk.src = 'https://telegram.org/js/telegram-web-app.js';
  sdk.onload = () => {
    window.Telegram.WebApp.ready();
    window.Telegram.WebApp.expand();
  };
  document.head.append(sdk);
}
