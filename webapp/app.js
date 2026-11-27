// Tell Telegram the Mini App is ready and expand it to full height
const tg = window.Telegram?.WebApp;
if (tg) {
  tg.ready();
  tg.expand();
}

let coins = [];

// Load coins from our server. If the server is not running
// (e.g. you just opened index.html in a browser), use mock-data.json.
async function loadCoins() {
  try {
    const res = await fetch("/api/coins");
    if (!res.ok) throw new Error("server error");
    coins = await res.json();
  } catch (e) {
    const res = await fetch("mock-data.json");
    coins = await res.json();
  }
  renderCoins(coins);
}

function renderCoins(list) {
  const ul = document.getElementById("coin-list");
  ul.innerHTML = "";

  for (const coin of list) {
    const changeClass = coin.change_24h >= 0 ? "up" : "down";
    const li = document.createElement("li");
    li.className = "coin";
    li.innerHTML = `
      <img src="${coin.image}" alt="">
      <div class="coin-name">
        <div>${coin.name}</div>
        <div class="coin-symbol">${coin.symbol}</div>
      </div>
      <div class="coin-price">
        <div>$${coin.price.toLocaleString("en-US")}</div>
        <div class="${changeClass}">${coin.change_24h.toFixed(2)}%</div>
      </div>
    `;
    ul.appendChild(li);
  }
}

// Search: filter the list by name or symbol
document.getElementById("search").addEventListener("input", (event) => {
  const text = event.target.value.toLowerCase();
  const filtered = coins.filter(
    (c) => c.name.toLowerCase().includes(text) || c.symbol.toLowerCase().includes(text)
  );
  renderCoins(filtered);
});

loadCoins();
