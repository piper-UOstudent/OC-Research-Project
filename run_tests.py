# Aided by Gemini
from collect_data import analyze_bios, analyze_tags, fetch_oc_posts, get_client, posts_per_account


def main():
    client = get_client() 
    limit = 100
    top_n = 10
    df = fetch_oc_posts(tag="original character", limit=limit, client=client)

    #analyze_tags(df, top_n=top_n) # top_tags.txt 
    #posts_per_account(df) # post_percentages.txt 
    analyze_bios(df["blog_name"], client=client, top_n=top_n) # bios.txt


if __name__ == "__main__":
    main()