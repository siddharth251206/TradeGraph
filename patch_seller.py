with open("seller_panel.html", "r", encoding="utf-8") as f:
    html = f.read()

# Add standard toggle styles
styles_insert = """
        /* Toggles */
        .toggle-switch { display: flex; align-items: center; cursor: pointer; gap: 8px; font-size: 0.875rem; font-weight: 500; margin-bottom: 12px; }
        .toggle-switch input { display: none; }
        .toggle-slider { width: 36px; height: 20px; background-color: var(--border); border-radius: 20px; position: relative; transition: 0.2s; }
        .toggle-slider::before { content: ""; position: absolute; width: 16px; height: 16px; border-radius: 50%; background-color: white; top: 2px; left: 2px; transition: 0.2s; }
        .toggle-switch input:checked + .toggle-slider { background-color: var(--accent); }
        .toggle-switch input:checked + .toggle-slider::before { transform: translateX(16px); }
"""
html = html.replace("/* Controls */", "/* Controls */\n" + styles_insert)

# Add the UI toggles in the sidebar
sidebar_insert = """
        <div class="form-group">
            <label>Buyer Profile Configuration</label>
            <label class="toggle-switch">
                <input type="checkbox" id="include-history-toggle">
                <div class="toggle-slider"></div>
                Include Buyer History (ID: 1)
            </label>
        </div>
"""
html = html.replace('<div class="form-group" style="flex:1; display:flex; flex-direction:column;">', sidebar_insert + '\n        <div class="form-group" style="flex:1; display:flex; flex-direction:column;">')

# Update fetch logic to pass buyer_account_id using query params!
js_replace = """
            try {
                const briefData = JSON.parse(document.getElementById('brief-input').value);
                
                // Inject the boolean directly into the brief if it handles it (or we can inject it via query string)
                if (document.getElementById('include-history-toggle').checked) {
                    briefData.include_buyer_history = true;
                } else {
                    briefData.include_buyer_history = false;
                }
                
                const qs = document.getElementById('include-history-toggle').checked ? '?buyer_account_id=1' : '';
                const res = await fetch('/run_with_verification' + qs, {
"""
html = html.replace("""            try {
                const briefData = JSON.parse(document.getElementById('brief-input').value);
                const res = await fetch('/run_with_verification', {""", js_replace)

with open("seller_panel.html", "w", encoding="utf-8") as f:
    f.write(html)
