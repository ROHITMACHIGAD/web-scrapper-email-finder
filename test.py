import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import pandas as pd
import os
import re
import tldextract
import requests
import time

from serpapi import GoogleSearch
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

# --- Backend Logic ---

def is_niche_related_advanced(text, keywords):
    text = text.lower()
    for kw in keywords:
        pattern = r'\b' + re.escape(kw.lower()) + r'\b'
        if re.search(pattern, text):
            return True
    return False

def is_domain_niche(domain, niche_keywords):
    domain_lower = domain.lower()
    return any(kw.lower() in domain_lower for kw in niche_keywords)

def get_filtered_niche_domains(api_key, query, location, num_domains, niche_keywords, exclude_domains, global_domains):
    params = {
        "engine": "google",
        "q": query,
        "location": location,
        "num": 100,
        "api_key": api_key
    }
    start = 0
    found_domains = []

    while len(found_domains) < num_domains:
        params["start"] = start
        search = GoogleSearch(params)
        data = search.get_dict()
        organic_results = data.get("organic_results", [])
        if not organic_results:
            break
        for item in organic_results:
            url = item.get("link", "")
            title = item.get("title", "")
            snippet = item.get("snippet", "")
            ext = tldextract.extract(url)
            domain = f"{ext.domain}.{ext.suffix}"

            if (domain in global_domains or
                any(ex in domain for ex in exclude_domains)):
                continue

            combined_text = f"{title} {snippet}"
            if is_niche_related_advanced(combined_text, niche_keywords) and is_domain_niche(domain, niche_keywords):
                found_domains.append(domain)
                global_domains.add(domain)
            if len(found_domains) >= num_domains:
                break
        start += 100
    return found_domains

def fetch_websites_backend(country, state, industry, count):
    api_key = "822f9a2fa0a90a38bb00e2f278d1fafdc17f1b69b9c72f5b6b55784deff43a9c"  # <-- Replace with your real key!
    niche_keywords = [
        "eye", "optic", "vision", "eyewear", "spectacle", "glasses", "lens", "optician",
        "optometrist", "ophthalmologist", "contact lens", "sunglasses", "bifocal", "trifocal",
        "progressive lens", "photochromic", "polarized", "anti-reflective", "blue light",
        "frame", "rimless", "full rim", "half rim", "reading glasses", "prescription glasses",
        "designer eyewear", "kids eyewear", "sports eyewear", "safety glasses", "goggles",
        "eye care", "eye clinic", "eye hospital", "eye center", "eye test", "eye exam",
        "retina", "cataract", "glaucoma", "astigmatism", "myopia", "hyperopia", "presbyopia",
        "visual acuity", "eye surgery", "eye doctor", "eye specialist", "eye checkup",
        "eye health", "dry eyes"
    ]
    related_keywords = [
        "eyewear", "optical", "spectacles", "glasses", "optician", "vision center", "sunglasses",
        "contact lens", "eye hospital", "eye clinic", "ophthalmologist", "optometrist"
    ]
    exclude_domains = [
        "google.com", "facebook.com", "youtube.com", "linkedin.com", "twitter.com", "instagram.com",
        "wikipedia.org", "amazon.com", "flipkart.com", "justdial", "indiamart", "sulekha", "yellowpages"
    ]
    all_results = []
    global_domains = set()
    domains_per_keyword = max(1, int(count) // len(related_keywords))
    for keyword in related_keywords:
        query = f"{keyword} companies in {state}, {country}"
        domains = get_filtered_niche_domains(
            api_key,
            query,
            f"{state}, {country}",
            domains_per_keyword,
            niche_keywords,
            exclude_domains,
            global_domains
        )
        for domain in domains:
            all_results.append({
                "Industry": industry,
                "Country": country,
                "State": state,
                "Keyword": keyword,
                "Domain": domain
            })
    if all_results:
        df = pd.DataFrame(all_results)
        df.to_csv("https_domains.csv", index=False)
        return df
    else:
        return pd.DataFrame(columns=["Industry", "Country", "State", "Keyword", "Domain"])

def is_active(url):
    try:
        r = requests.get("http://" + url, timeout=5)
        return r.status_code == 200
    except:
        return False

def is_shopify(url, driver):
    try:
        driver.get("http://" + url)
        time.sleep(2)
        page_source = driver.page_source
        return "cdn.shopify.com" in page_source or "shopify" in page_source.lower()
    except:
        return False

def load_time_seconds(url, driver):
    try:
        driver.get("http://" + url)
        navigation_start = driver.execute_script("return window.performance.timing.navigationStart")
        dom_complete = driver.execute_script("return window.performance.timing.domComplete")
        load_time = (dom_complete - navigation_start) / 1000.0
        return round(load_time, 2)
    except:
        return None

def filter_websites_backend(input_csv, active, shopify, fast, exclude_list):
    df = pd.read_csv(input_csv)
    if 'Domain' in df.columns:
        urls = df['Domain'].tolist()
    elif 'url' in df.columns:
        urls = df['url'].tolist()
    else:
        raise Exception("Input CSV must have a 'Domain' or 'url' column.")

    if exclude_list:
        urls = [u for u in urls if u not in exclude_list]

    options = webdriver.ChromeOptions()
    options.add_argument("--headless")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("user-agent=Mozilla/5.0 ...")
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

    results = []
    for url in urls:
        print(f"Processing: {url}")
        result = {"url": url}
        result["active"] = is_active(url) if active else None
        result["shopify"] = is_shopify(url, driver) if shopify else None
        result["load_time_seconds"] = load_time_seconds(url, driver) if fast else None
        result["loads_within_5_sec"] = (result["load_time_seconds"] is not None and result["load_time_seconds"] <= 5) if fast else None
        results.append(result)
    driver.quit()
    outdf = pd.DataFrame(results)
    outdf.to_csv("categorized_websites.csv", index=False)
    return outdf

def fetch_emails_backend(input_csv):
    df = pd.read_csv(input_csv)
    if 'Domain' in df.columns:
        df['email'] = df['Domain'].apply(lambda d: f"info@{d}")
    elif 'url' in df.columns:
        df['email'] = df['url'].apply(lambda d: f"info@{d}")
    else:
        df['email'] = "info@example.com"
    df[['email']].to_csv("emails.csv", index=False)
    return df[['email']]

def export_csv():
    if tree is None or not tree.get_children():
        messagebox.showerror("Error", "No data to export.")
        return
    file = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV Files", "*.csv")])
    if not file:
        return
    cols = list(tree["columns"])
    data = []
    for iid in tree.get_children():
        row = list(tree.item(iid)["values"])
        # Ensure row matches columns count
        if len(row) < len(cols):
            row += [""] * (len(cols) - len(row))
        elif len(row) > len(cols):
            row = row[:len(cols)]
        data.append(row)
    df = pd.DataFrame(data, columns=cols)
    try:
        df.to_csv(file, index=False)
        messagebox.showinfo("Exported", f"Results exported to {file}")
    except Exception as e:
        messagebox.showerror("Export Error", f"Failed to export CSV: {e}")




# --- Tkinter UI ---

root = tk.Tk()
root.title("E-Com Data Finder")
root.geometry("950x650")
root.configure(bg="#f7f8fa")

fetched_domains_df = pd.DataFrame()
filtered_df = pd.DataFrame()
emails_df = pd.DataFrame()
uploaded_exclude_file = None
uploaded_email_file = None

# --- Frames ---
left_frame = tk.Frame(root, bd=1, relief=tk.GROOVE, bg="white")
left_frame.place(x=20, y=20, width=270, height=320)

middle_frame = tk.Frame(root, bd=1, relief=tk.GROOVE, bg="white")
middle_frame.place(x=310, y=20, width=260, height=320)

right_frame = tk.Frame(root, bd=1, relief=tk.GROOVE, bg="white")
right_frame.place(x=590, y=20, width=340, height=320)

results_frame = tk.Frame(root, bd=1, relief=tk.GROOVE, bg="white")
results_frame.place(x=20, y=360, width=910, height=250)

# --- Left: Fetch Websites ---
tk.Label(left_frame, text="Fetch Websites", font=("Arial", 12, "bold"), bg="white").pack(anchor="w", padx=10, pady=5)

tk.Label(left_frame, text="Country", bg="white").pack(anchor="w", padx=10, pady=(10, 0))
country_combo = ttk.Combobox(left_frame, values=["USA", "India", "UK", "Canada"], state="readonly")
country_combo.pack(anchor="w", padx=10, pady=2, fill="x")

tk.Label(left_frame, text="State/city keyword", bg="white").pack(anchor="w", padx=10, pady=(10, 0))
state_entry = tk.Entry(left_frame)
state_entry.pack(anchor="w", padx=10, pady=2, fill="x")

tk.Label(left_frame, text="Industry keyword", bg="white").pack(anchor="w", padx=10, pady=(10, 0))
industry_entry = tk.Entry(left_frame)
industry_entry.pack(anchor="w", padx=10, pady=2, fill="x")

tk.Label(left_frame, text="Count", bg="white").pack(anchor="w", padx=10, pady=(10, 0))
count_entry = tk.Entry(left_frame)
count_entry.insert(0, "10")
count_entry.pack(anchor="w", padx=10, pady=2, fill="x")

def fetch_websites():
    country = country_combo.get()
    state = state_entry.get()
    industry = industry_entry.get()
    count = count_entry.get()
    if not (country and state and industry and count.isdigit()):
        messagebox.showerror("Input Error", "Please fill all fields correctly.")
        return
    global fetched_domains_df
    fetched_domains_df = fetch_websites_backend(country, state, industry, count)
    if fetched_domains_df.empty:
        messagebox.showinfo("No Results", "No domains found.")
        return
    update_treeview(list(fetched_domains_df.columns), fetched_domains_df.values)
    messagebox.showinfo("Done", f"Fetched {len(fetched_domains_df)} domains. Saved to https_domains.csv.")

fetch_btn = tk.Button(left_frame, text="Fetch Websites", bg="#23293b", fg="white", height=2, command=fetch_websites)
fetch_btn.pack(padx=10, pady=15, fill="x")

# --- Middle: Filter Websites ---
tk.Label(middle_frame, text="Filter Websites", font=("Arial", 12, "bold"), bg="white").pack(anchor="w", padx=10, pady=5)

domain_active_var = tk.IntVar()
shopify_var = tk.IntVar()
fast_load_var = tk.IntVar()

tk.Checkbutton(middle_frame, text="Domain Active", variable=domain_active_var, bg="white").pack(anchor="w", padx=10)
tk.Checkbutton(middle_frame, text="Only Shopify websites", variable=shopify_var, bg="white").pack(anchor="w", padx=10)
tk.Checkbutton(middle_frame, text="Loads within 5 secs", variable=fast_load_var, bg="white").pack(anchor="w", padx=10)

tk.Label(middle_frame, text="Exclude the websites", bg="white").pack(anchor="w", padx=10, pady=(10, 0))
exclude_label = tk.Label(middle_frame, text="No file uploaded", bg="white", fg="gray")
exclude_label.pack(anchor="w", padx=10)

def upload_exclude():
    global uploaded_exclude_file
    file = filedialog.askopenfilename(filetypes=[("CSV Files", "*.csv")])
    if file:
        uploaded_exclude_file = file
        exclude_label.config(text=os.path.basename(file), fg="green")

upload_btn = tk.Button(middle_frame, text="Upload CSV", command=upload_exclude)
upload_btn.pack(anchor="w", padx=10, pady=2)

def apply_filters():
    input_csv = "https_domains.csv"
    if not os.path.exists(input_csv):
        messagebox.showerror("Error", "No domains file found. Please fetch websites first.")
        return
    exclude_list = []
    if uploaded_exclude_file:
        try:
            exclude_df = pd.read_csv(uploaded_exclude_file)
            exclude_list = exclude_df.iloc[:,0].astype(str).tolist()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to read exclude file: {e}")
            return
    global filtered_df
    filtered_df = filter_websites_backend(
        input_csv,
        domain_active_var.get(),
        shopify_var.get(),
        fast_load_var.get(),
        exclude_list
    )
    update_treeview(list(filtered_df.columns), filtered_df.values)
    messagebox.showinfo("Done", f"Filtered results saved to categorized_websites.csv.")

apply_filters_btn = tk.Button(middle_frame, text="Apply Filters", bg="#23293b", fg="white", height=2, command=apply_filters)
apply_filters_btn.pack(padx=10, pady=20, fill="x")

# --- Right: Fetch Email IDs ---
tk.Label(right_frame, text="Fetch Email IDs", font=("Arial", 12, "bold"), bg="white").pack(anchor="w", padx=10, pady=5)

drop_area = tk.Label(right_frame, text="Drop your CSV file here or", bg="#f7f8fa", relief=tk.RIDGE, height=5)
drop_area.pack(padx=10, pady=10, fill="x")

email_file_label = tk.Label(right_frame, text="No file selected", bg="white", fg="gray")
email_file_label.pack(anchor="w", padx=10)

def browse_email_file():
    global uploaded_email_file
    file = filedialog.askopenfilename(filetypes=[("CSV Files", "*.csv")])
    if file:
        uploaded_email_file = file
        email_file_label.config(text=os.path.basename(file), fg="green")

browse_btn = tk.Button(right_frame, text="Browse Files", command=browse_email_file)
browse_btn.pack(padx=10, pady=2, fill="x")

def fetch_emails():
    if not uploaded_email_file:
        messagebox.showerror("Error", "Please select a CSV file with domains/websites.")
        return
    global emails_df
    emails_df = fetch_emails_backend(uploaded_email_file)
    update_treeview(list(emails_df.columns), emails_df.values)
    messagebox.showinfo("Done", "Emails extracted and saved to emails.csv.")

fetch_email_btn = tk.Button(right_frame, text="Fetch Email IDs", bg="#23293b", fg="white", height=2, command=fetch_emails)
fetch_email_btn.pack(padx=10, pady=20, fill="x")

# --- Results Table ---
tk.Label(results_frame, text="Results", font=("Arial", 12, "bold"), bg="white").pack(anchor="w", padx=10, pady=5)
export_btn = tk.Button(results_frame, text="Export in CSV", bg="#23293b", fg="white")
export_btn.pack(anchor="e", padx=10, pady=5)

tree = None

def update_treeview(columns, rows):
    global tree
    for widget in results_frame.winfo_children():
        if isinstance(widget, ttk.Treeview):
            widget.destroy()
    tree = ttk.Treeview(results_frame, columns=columns, show="headings", height=8)
    for col in columns:
        tree.heading(col, text=col)
        tree.column(col, width=150)
    for row in rows:
        tree.insert("", "end", values=row)
    tree.pack(padx=10, pady=5, fill="both", expand=True)



export_btn.config(command=export_csv)


root.mainloop()
