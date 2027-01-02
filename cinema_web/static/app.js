// Small helpers. Every page also works without this file.
const money = (amount) => `Rs. ${amount.toLocaleString("en-US")}`;

function setUpSeats(form) {
  const most = Number(form.dataset.max);
  const boxes = [...form.querySelectorAll('input[name="seats"]')];
  const [chosen, total, view] = ["chosen", "total", "view"].map((id) => document.getElementById(id));
  const button = form.querySelector("[data-next]");

  function refresh() {
    const seats = boxes.filter((box) => box.checked);
    boxes.filter((box) => !box.checked && !box.closest(".booked, .closed"))
      .forEach((box) => { box.disabled = seats.length >= most; });
    chosen.textContent = seats.length ? seats.map((box) => box.value).join(", ") : "Tap a seat to choose it.";
    total.textContent = seats.length ? money(seats.reduce((sum, box) => sum + Number(box.dataset.price), 0)) : "";
    button.disabled = seats.length === 0;
  }

  form.addEventListener("change", (event) => {
    view.textContent = event.target.checked ? `${event.target.value}: ${event.target.dataset.view}` : "";
    refresh();
  });
  window.addEventListener("pageshow", refresh);
  refresh();
}

function setUpPayment(form) {
  const parts = [...form.querySelectorAll("[data-method]")];
  const refresh = () => {
    const method = form.querySelector('input[name="method"]:checked').value;
    parts.forEach((part) => { part.hidden = part.dataset.method !== method; });
  };
  form.addEventListener("change", refresh);
  refresh();
}

document.querySelectorAll(".seating").forEach(setUpSeats);
document.querySelectorAll(".pay").forEach(setUpPayment);
document.querySelectorAll("[data-print]").forEach((button) => button.addEventListener("click", () => window.print()));
document.querySelectorAll("[data-confirm]").forEach((form) => form.addEventListener("submit", (event) => {
  if (!window.confirm(form.dataset.confirm)) event.preventDefault();
}));
