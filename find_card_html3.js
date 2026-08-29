const fs = require('fs');
const html = fs.readFileSync('seller_panel.html', 'utf8');
const start = html.indexOf('            // SLATE CARDS');
const end = html.indexOf('        }', start + 100);
console.log(html.substring(start, end));
