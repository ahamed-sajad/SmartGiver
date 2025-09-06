document.getElementById('giftForm').addEventListener('submit', function(e) {
  e.preventDefault();

  const userInput = {
    Occasion: document.getElementById('occasion').value.trim().toLowerCase(),
    Recipient: document.getElementById('recipient').value.trim().toLowerCase(),
    AgeGroup: document.getElementById('age').value.trim().toLowerCase(),
    Interests: document.getElementById('interests').value.trim().toLowerCase(),
    GiftStyle: document.getElementById('style').value.trim().toLowerCase(),
    Budget: document.getElementById('budget').value.trim().toLowerCase()
  };

  fetch("http://127.0.0.1:5000/predict", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(userInput)
  })
  .then(res => res.json())
  .then(data => {
    if (data.predicted_category) {
      // ✅ Redirect to result page with the prediction in URL
      const encodedGift = encodeURIComponent(data.predicted_category);
      window.location.href = `result.html?gift=${encodedGift}`;
    } else {
      alert("❌ Error: " + data.error);
    }
  })
  .catch(error => {
    alert("❌ Request failed: " + error.message);
  });
});
