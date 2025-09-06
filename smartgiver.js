// Redirect to Home Page after the video ends (5 seconds)
document.getElementById('loading-video').onended = function() {
    window.location.href = "home.html"; // Redirects to home page
};
