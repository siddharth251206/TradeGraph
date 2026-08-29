import re

with open("ui/index.html", "r", encoding="utf-8") as f:
    content = f.read()

# Add the HTML container for content rejections
html_patch = """
            <!-- Exclusions -->
            <h2 class="section-title">Why Not? (Rights & Legal Exclusions)</h2>
            <div class="slate-grid" id="exclusions-container">
                <!-- Exclusion cards injected here -->
            </div>

            <!-- Content Rejections -->
            <h2 class="section-title">Why Not? (Content & Business Logic Exclusions)</h2>
            <div class="slate-grid" id="content-rejections-container">
                <!-- Content rejection cards injected here -->
            </div>
"""

content = re.sub(
    r'<!-- Exclusions -->\s*<h2 class="section-title">Why Not\? \(Rights & Legal Exclusions\)<\/h2>\s*<div class="slate-grid" id="exclusions-container">\s*<!-- Exclusion cards injected here -->\s*<\/div>',
    html_patch.strip(),
    content
)

# Add the JS element reference
js_patch = """
        const slateContainer = document.getElementById('slate-container');
        const exclusionsContainer = document.getElementById('exclusions-container');
        const contentRejectionsContainer = document.getElementById('content-rejections-container');
"""

content = re.sub(
    r"const slateContainer = document.getElementById\('slate-container'\);\s*const exclusionsContainer = document.getElementById\('exclusions-container'\);",
    js_patch.strip(),
    content
)

# Add the JS clear action
js_patch_clear = """
            slateContainer.innerHTML = '';
            exclusionsContainer.innerHTML = '';
            contentRejectionsContainer.innerHTML = '';
"""

content = re.sub(
    r"slateContainer\.innerHTML = '';\s*exclusionsContainer\.innerHTML = '';",
    js_patch_clear.strip(),
    content
)

# Add the JS render action
js_patch_render = """
            // 2. Render Exclusions (Rights & Legal)
            if (!data.metadata.rights_exclusions || data.metadata.rights_exclusions.length === 0) {
                exclusionsContainer.innerHTML = `<p style="color: #888">No major alternatives were legally excluded.</p>`;
            } else {
                data.metadata.rights_exclusions.slice(0, 5).forEach(excl => {
                    const card = `
                        <div class="card excluded">
                            <div class="card-header">
                                <h3 class="card-title" style="color: var(--danger)">${excl.title || 'Unknown Title'}</h3>
                                <div class="badge">LEGAL BLOCKED</div>
                            </div>
                            <ul class="explanations">
                                <li>${excl.reason}</li>
                            </ul>
                        </div>
                    `;
                    exclusionsContainer.insertAdjacentHTML('beforeend', card);
                });
            }

            // 3. Render Content & Business Logic Exclusions
            if (!data.metadata.content_rejections || data.metadata.content_rejections.length === 0) {
                contentRejectionsContainer.innerHTML = `<p style="color: #888">No titles were excluded due to business logic or constraint failures.</p>`;
            } else {
                data.metadata.content_rejections.slice(0, 5).forEach(excl => {
                    const card = `
                        <div class="card excluded">
                            <div class="card-header">
                                <h3 class="card-title" style="color: coral">${excl.title_name || 'Unknown Title'}</h3>
                                <div class="badge" style="background-color:rgba(255,127,80,0.15);color:coral;border-color:coral;">LOGIC BLOCKED</div>
                            </div>
                            <ul class="explanations">
                                <li>${excl.reason || excl.explanations?.[0] || 'Unknown constraint failure'}</li>
                            </ul>
                        </div>
                    `;
                    contentRejectionsContainer.insertAdjacentHTML('beforeend', card);
                });
            }
"""

content = re.sub(
    r'// 2\. Render Exclusions\s*if \(\!data\.metadata\.rights_exclusions.*?\}\s*\}\s*<\/script>',
    js_patch_render.strip() + "\n        }\n    </script>",
    content,
    flags=re.DOTALL
)

with open("ui/index.html", "w", encoding="utf-8") as f:
    f.write(content)

print("UI patched successfully.")
