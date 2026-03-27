import os
import re

tex_file = "main.tex"
bib_file = "biblography.bib"
fig_dir = "Fig"

print("\nReading LaTeX file:", tex_file)

with open(tex_file, encoding="utf8") as f:
    tex = f.read()

# --------------------------------------------------
# CREATE COMMENT-FREE VERSION FOR PARSING ONLY
# --------------------------------------------------

tex_nocomment = re.sub(r'(?<!\\)%.*', '', tex)

# --------------------------------------------------
# FIND FIGURES (ONLY NON-COMMENTED ONES)
# --------------------------------------------------

pattern = r'\\includegraphics(?:\[[^\]]*\])?\{([^}]*)\}'
matches = list(re.finditer(pattern, tex_nocomment))

updates = {}
expected_files = []

print("\n--- Checking figures in order ---\n")

for i, m in enumerate(matches, start=1):

    path = m.group(1).strip()

    base = os.path.basename(path)
    name, ext = os.path.splitext(base)

    if ext == "":
        continue

    new_name = f"fig{i}{ext}"

    old_disk = os.path.join(fig_dir, base)
    new_disk = os.path.join(fig_dir, new_name)

    expected_files.append(new_name)

    if base == new_name:
        print("OK:", base)
        continue

    if os.path.exists(old_disk):

        os.rename(old_disk, new_disk)

        updates[path] = f"{fig_dir}/{new_name}"

        print(f"Renamed: '{base}' -> '{new_name}'")

    else:
        print("WARNING missing:", old_disk)

# --------------------------------------------------
# UPDATE TEX FILE
# --------------------------------------------------

for old,new in updates.items():
    tex = tex.replace(old,new)

if updates:
    with open(tex_file,"w",encoding="utf8") as f:
        f.write(tex)

    print("\nUpdated LaTeX figure references.")

# --------------------------------------------------
# REMOVE UNUSED FIGURES
# --------------------------------------------------

print("\n--- Removing unused figures ---\n")

for f in os.listdir(fig_dir):

    if f not in expected_files:
        os.remove(os.path.join(fig_dir,f))
        print("Removed:",f)
    else:
        print("Kept:",f)

# --------------------------------------------------
# FIND USED CITATIONS
# --------------------------------------------------

print("\n--- Checking citations ---\n")

cite_pattern = r'\\cite\w*\{([^}]*)\}'
cites = re.findall(cite_pattern, tex_nocomment)

used_keys = set()

for c in cites:
    for k in c.split(","):
        used_keys.add(k.strip())

for k in sorted(used_keys):
    print("Used:",k)

# --------------------------------------------------
# CLEAN BIB FILE
# --------------------------------------------------

print("\n--- Cleaning bibliography ---\n")

with open(bib_file,encoding="utf8") as f:
    bib = f.read()

entries = re.split(r'\n@',bib)

kept=[]
removed=[]

for entry in entries:

    m = re.search(r'\{\s*([^,]+)\s*,',entry)

    if not m:
        continue

    key = m.group(1)

    if key in used_keys:
        kept.append(entry)
    else:
        removed.append(key)

for r in removed:
    print("Removed unused citation:",r)

with open(bib_file,"w",encoding="utf8") as f:

    for i,e in enumerate(kept):

        if i==0:
            f.write(e)
        else:
            f.write("\n@"+e)

print("\nBibliography cleaned.")

print("\n--- Cleanup complete ---\n")
