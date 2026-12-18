// build.js - Build script for dashboard
// Inlines CSS and JS into index.html for deployment
// Usage:
//   1. python gerar_dashboard.py "EXPEDICOES BHSJXXIII 2025_2026.ods" -o index.html
//   2. node build.js

const fs = require('fs');
const path = require('path');
const CleanCSS = require('clean-css');

const SOURCE_HTML = path.join(__dirname, 'index.html');
const OUT_DIR = path.join(__dirname, 'dist');
const OUT_HTML = path.join(OUT_DIR, 'index.html');

// Ensure output directory exists
if (!fs.existsSync(OUT_DIR)) {
  fs.mkdirSync(OUT_DIR, { recursive: true });
}

// Read generated index.html (with all data inline)
const html = fs.readFileSync(SOURCE_HTML, 'utf-8');

// Extract CSS from <style> block
const styleMatch = html.match(/<style[^>]*>([\s\S]*?)<\/style>/);
const rawCSS = styleMatch ? styleMatch[1] : '';

// Extract JS from <script> block
const scriptMatch = html.match(/<script[^>]*>([\s\S]*?)<\/script>/);
const rawJS = scriptMatch ? scriptMatch[1] : '';

// Extract HTML skeleton without CSS/JS blocks
const htmlWithoutAssets = html
  .replace(/<style[^>]*>[\s\S]*?<\/style>/, '')
  .replace(/<script[^>]*>[\s\S]*?<\/script>/, '');

// Minify CSS
const cleanCSS = new CleanCSS({
  level: 2,
  inline: ['all']
});
const minifiedCSS = cleanCSS.minify(rawCSS).styles;

async function build() {
  // Build final HTML: inline CSS and JS
  let finalHTML = htmlWithoutAssets
    // Replace CSS link with inline CSS
    .replace(
      /<link[^>]*style\.min\.css[^>]*>/g,
      '<style>' + minifiedCSS + '</style>'
    )
    // Replace external JS script with inline JS
    .replace(
      /<script[^>]*app\.min\.js[^>]*><\/script>/g,
      '<script>' + rawJS + '</script>'
    )
    // Add service worker registration
    .replace(
      /<\/body>/,
      `<script>
      if ('serviceWorker' in navigator) {
        window.addEventListener('load', () => {
          navigator.serviceWorker.register('sw.js')
            .then(reg => console.log('SW registered:', reg.scope))
            .catch(err => console.log('SW registration failed:', err));
        });
      }
      </script>
      </body>`
    );

  // Write final HTML
  fs.writeFileSync(OUT_HTML, finalHTML);

  console.log('Build completed successfully!');
  console.log('Output: ' + OUT_HTML);
  console.log('CSS inline: ' + minifiedCSS.length + ' bytes');
  console.log('JS inline: ' + rawJS.length + ' bytes');
  console.log('HTML total: ' + finalHTML.length + ' bytes (' + (finalHTML.length/1024).toFixed(1) + ' KB)');

  // Calculate savings
  const originalSize = fs.readFileSync(SOURCE_HTML, 'utf-8').length;
  console.log('\nOriginal: ' + (originalSize/1024).toFixed(1) + ' KB');
  console.log('Optimized: ' + (finalHTML.length/1024).toFixed(1) + ' KB');
  console.log('Savings: ' + ((1 - finalHTML.length/originalSize)*100).toFixed(1) + '%');
}

build().catch(err => {
  console.error('Build failed:', err);
  process.exit(1);
});
