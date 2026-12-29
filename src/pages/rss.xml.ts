import rss from "@astrojs/rss";
import { getCollection } from "astro:content";
import type { APIContext } from "astro";

export async function GET(context: APIContext) {
  const posts = (await getCollection("blog")).sort((a, b) =>
    b.data.date.localeCompare(a.data.date),
  );
  return rss({
    title: "Kartesyo Weekly Data Briefs",
    description:
      "Weekly public-domain data journalism tracking U.S. auto & home insurance rate hikes and FDA/CPSC consumer recalls.",
    site: context.site || "https://kartesyo.com",
    items: posts.map((post) => ({
      title: post.data.title,
      pubDate: new Date(`${post.data.date}T12:00:00Z`),
      description: post.data.description,
      link: `/blog/${post.id}/`,
    })),
  });
}
