// build.js - Build script for dashboard
// Minifies CSS/JS inline in index.html for deployment
// Usage:
//   1. python gerar_dashboard.py "EXPEDICOES BHSJXXIII 2025_2026.ods" -o index.html
//   2. node build.js

const fs = require('fs');
const path = require('path');
const { minify } = require('terser');
const CleanCSS = require('clean-css');

const SOURCE_HTML = path.join(__dirname, 'index.html');
const OUTPUT_DIR = path.join(__dirname, 'dist');
const OUTPUT_HTML = path.join(OUTPUT_DIR, 'index.html');

// Ensure output directory exists
if (!fs.existsSync(OUTPUT_DIR)) {
  fs.mkdirSync(OUTPUT_DIR, { recursive: true });
}

// Read generated index.html (with all data inline)
const html = fs.readFileSync(SOURCE_HTML, 'utf-8');

// Extract CSS from <style> block
const styleMatch = html.match(/<style[^>]*>([\s\S]*?)<\/style>/);
const rawCSS = styleMatch ? styleMatch[1] : '';

// Extract JS from <script> block
const scriptMatch = html.match(/<script[^>]*>([\s\S]*?)<\/script>/);
const rawJS = scriptMatch ? scriptMatch[1] : '';

// Minify CSS
const cleanCSS = new CleanCSS({
  level: 2,
  inline: ['all']
});
const minifiedCSS = cleanCSS.minify(rawCSS).styles;

// Minify JS (preserve function names, just minify whitespace)
async function minifyJS() {
  const result = await minify(rawJS, {
    compress: {
      drop_console: false,
      drop_debugger: false,
      passes: 2
    },
    mangle: {
      toplevel: false  // Keep function names readable
    },
    format: {
      comments: false,
      ecma: 2020
    }
  });
  return result.code;
}

async function build() {
  const minifiedJS = await minifyJS();

  // Build final HTML:
  // 1. Remove original <style>...</style> and <script>...</script> blocks
  let finalHTML = html
    .replace(/<style[^>]*>[\s\S]*?<\/style>/, `<style>${minifiedCSS}</style>`)
    .replace(/<script[^>]*>([\s\S]*?)<\/script>/, `<script>${minifiedJS}</script>`)
    // Add service worker registration before </body>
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
  fs.writeFileSync(OUTPUT_HTML, finalHTML);

  console.log('Build completed successfully!');
  console.log(`Output: ${OUTPUT_HTML}`);
  console.log(`CSS inline: ${minifiedCSS.length} bytes`);
  console.log(`JS inline: ${minifiedJS.length} bytes`);
  console.log(`HTML total: ${finalHTML.length} bytes (${(finalHTML.length/1024).toFixed(1)} KB)`);

  // Calculate savings
  const originalSize = fs.readFileSync(path.join(__dirname, 'index.html'), 'utf-8').length;
  console.log(`\nOriginal: ${(originalSize/1024).toFixed(1)} KB`);
  console.log(`Optimized: ${(finalHTML.length/1024).toFixed(1)} KB`);
  console.log(`Savings: ${((1 - finalHTML.length/originalSize)*100).toFixed(1)}%`);
}

build().catch(err => {
  console.error('Build failed:', err);
  process.exit(1);
});
