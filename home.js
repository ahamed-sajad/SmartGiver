// Smooth Scroll Function for Navigation Links
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function (e) {
        e.preventDefault();

        // Scroll to the target section smoothly
        document.querySelector(this.getAttribute('href')).scrollIntoView({
            behavior: 'smooth',
            block: 'start'
        });
    });
});

// Optional: Set up video auto-play for better user experience
const backgroundVideo = document.getElementById("background-video");
if (backgroundVideo) {
    backgroundVideo.play();
}

window.addEventListener("DOMContentLoaded", () => { setTimeout(() => { document.querySelector(".cta-btn").classList.add("shine"); }, 2000); });

document.addEventListener("DOMContentLoaded", function () {
  AOS.init({
    once: false,
    duration: 1000,
  });
});