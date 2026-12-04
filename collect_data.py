# Aided by Gemini
import os
from collections import Counter
from pathlib import Path

import pandas as pd
from pytumblr_master import pytumblr
from sklearn.feature_extraction.text import CountVectorizer

from bs4 import BeautifulSoup, MarkupResemblesLocatorWarning
import warnings # because BeautifulSoup is being annoying 

warnings.filterwarnings("ignore", category=MarkupResemblesLocatorWarning)
#MarkupResemblesLocatorWarning error

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

limit = 100 
top_n = 10

# Bunch of files for output
files_dir = Path("main/files")
t = open(files_dir / "top_tags.txt", "w")
b = open(files_dir / "bios.txt", "w")
p = open(files_dir / "post_percentages.txt", "w")

# Basic functions for fetching and analyzing Tumblr data
def get_client() -> pytumblr.TumblrRestClient:
    """Create and return an authenticated Tumblr REST client from env vars."""
    required_vars = [
        "TUMBLR_CONSUMER_KEY",
        "TUMBLR_CONSUMER_SECRET",
        "TUMBLR_OAUTH_TOKEN",
        "TUMBLR_OAUTH_SECRET",
    ]
    missing = [var for var in required_vars if not os.environ.get(var)]
    if missing:
        raise EnvironmentError(
            f"Missing required environment variables: {', '.join(missing)}"
        )

    return pytumblr.TumblrRestClient(
        os.environ["TUMBLR_CONSUMER_KEY"],
        os.environ["TUMBLR_CONSUMER_SECRET"],
        os.environ["TUMBLR_OAUTH_TOKEN"],
        os.environ["TUMBLR_OAUTH_SECRET"],
    )

def strip_html(html_text: str) -> str:
    """Convert HTML snippets into plain text."""
    if not html_text:
        return ""
    #ERROR: 
    return BeautifulSoup(html_text, "html.parser").get_text(" ", strip=True) 


# Get a DataFrame object of our posts
def fetch_oc_posts(
    tag: str = "original character",
    limit: int = limit,
    client: pytumblr.TumblrRestClient | None = None,
) -> pd.DataFrame:
    """Fetch posts for a tag and return a DataFrame."""
    client = get_client() # Use the client we got at the start
    response = client.tagged(tag, limit=limit) or [] # tagged() is a pytumblr method for fetching posts with a specified tag. Parameters are the tag (given in func) and the # of posts to fetch

    """By default, tagged() only goes up to 20 posts even if the limit parameter is >20, this way it goes to the limit we actually set"""
    if limit > 20:
        i = 20
        while i < limit:
            response.extend(client.tagged(tag, limit=i,) or [])
            i += 20

    rows = []
    for post in response: # for each post in our list response...
        summary = strip_html(post.get("summary", "")) 
        body = strip_html(post.get("body", ""))
        rows.append({ # add each of these:
            "blog_name": post.get("blog_name", ""), 
            "tags": post.get("tags", []),
            "note_count": post.get("note_count", 0),
            "text_content": f"{summary} {body}".strip(),
        })

    return pd.DataFrame(rows) # returns posts we collected as an organized DataFrame


# Analysis functions for Tumblr data
def analyze_tags(df: pd.DataFrame, top_n: int = top_n) -> list[tuple[str, int]]:
    """Return and print the most common co-occurring tags."""
    all_tags = [ 
        str(tag).lower().strip() # 'data' parameter, convert each tag to lowercase and remove leading/trailing whitespace
        for tags in df["tags"] # index
        if isinstance(tags, list) # cols
        for tag in tags  # values
    ]
    counts = Counter(all_tags) 
    counts.pop("original character", None) # Remove these tags to focus on co-occurring tags
    counts.pop("oc", None)

    t.truncate() # Clear the output file before writing new data
    top_tags = counts.most_common(top_n)
    t.write(f"--- Top {top_n} Co-occurring Tags ---\n") 
    t.write(f"Total posts: {limit}\n\n")
    for tag, count in top_tags:
        t.write(f"#{tag}: {count} posts\n")
    t.close()
    return top_tags


def analyze_bios(
    blog_names,
    client: pytumblr.TumblrRestClient | None = None,
    top_n: int = top_n,
) -> list[tuple[str, int]]:
    """Fetch blog bios for unique blog names and print frequent words."""
    if hasattr(blog_names, "columns") and "blog_name" in blog_names.columns:
        blog_names = blog_names["blog_name"]

    client = client or get_client()
    bios = []

    for raw_name in set(blog_names):
        if not raw_name:
            continue
        name = str(raw_name).strip()
        if not name:
            continue
        try:
            info = client.blog_info(name)
            raw_desc = info.get("blog", {}).get("description", "")
            clean_desc = strip_html(raw_desc)
            if clean_desc:
                bios.append(clean_desc)
        except Exception:
            continue

    if not bios:
        print("No bios collected.")
        return []

    vectorizer = CountVectorizer(stop_words="english", max_features=top_n)
    matrix = vectorizer.fit_transform(bios)
    freqs = zip(vectorizer.get_feature_names_out(), matrix.toarray().sum(axis=0))
    ranked = sorted(freqs, key=lambda item: item[1], reverse=True)

    b.truncate() # Clear the output file before writing new data
    b.write(f"--- Top {top_n} Most Common Words in OC Creator Bios ---\n\n")
    for word, freq in ranked:
        b.write(f"{word}: {freq}\n")
    b.close()
    return ranked

def posts_per_account(df: pd.DataFrame) -> pd.Series:
    """Write summary stats and top accounts by OC post count."""
    counts = df["blog_name"].value_counts()
    p.write("--- OC Posts per Account Summary ---\n\n")
    p.write(f"{counts.describe().to_string()}\n")
    p.write("\nTop 5 Most Active OC Blogs:\n\n")
    p.write(f"{counts.head(5).to_string()}\n")
    p.close()
    return counts
