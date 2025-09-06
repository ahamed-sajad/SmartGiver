document.getElementById("giftForm").addEventListener("submit", function (e) {
  e.preventDefault();

  const btn = document.getElementById("submitBtn");
  const resultEl = document.getElementById("result");
  const errorEl  = document.getElementById("error");
  if (resultEl) resultEl.textContent = "";
  if (errorEl)  errorEl.textContent  = "";

  // collect & normalize to match model encoders (lowercase)
  const userInput = {
    Occasion:  document.getElementById("occasion").value.trim().toLowerCase(),
    Recipient: document.getElementById("recipient").value.trim().toLowerCase(),
    AgeGroup:  document.getElementById("age").value.trim().toLowerCase(),
    Interests: document.getElementById("interests").value.trim().toLowerCase(),
    GiftStyle: document.getElementById("style").value.trim().toLowerCase(),
    Budget:    document.getElementById("budget").value.trim().toLowerCase()
  };

  // simple required check (frontend)
  for (const [k, v] of Object.entries(userInput)) {
    if (!v) {
      if (errorEl) errorEl.textContent = `Please fill: ${k}`;
      return;
    }
  }

  // disable button during request
  if (btn) {
    btn.disabled = true;
    btn.textContent = "Predicting…";
  }

  fetch("http://127.0.0.1:5000/predict", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(userInput)
  })
  .then(response => response.json())
  .then(data => {
    if (data.predicted_category) {
      // Optional: show the category here too
      if (resultEl) {
        resultEl.textContent = "🎁 Suggested Gift Category: " + data.predicted_category;
      }

      // ✅ save inputs + predicted category for next page
      sessionStorage.setItem("smartgiver_input", JSON.stringify(userInput));
      sessionStorage.setItem("smartgiver_category", data.predicted_category);

      // ✅ go to shop page (this page will call /shop-suggest)
      window.location.href = "shop.html"; // change path if shop.html is elsewhere
    } else {
      if (errorEl) errorEl.textContent = "❌ " + (data.error || "Unknown error");
    }
  })
  .catch(error => {
    if (errorEl) errorEl.textContent = "❌ Request failed: " + error.message;
  })
  .finally(() => {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "🔍 Get Gift Suggestion";
    }
  });
});
