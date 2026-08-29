const fs = require('fs');
const html = fs.readFileSync('seller_panel.html', 'utf8');
const start = html.indexOf('<div class="card">');
const end = html.indexOf('</div>', html.indexOf('</div>', start) + 500);
console.log(html.substring(start, end));
