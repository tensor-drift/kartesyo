import { defineCollection, z } from "astro:content";
import { glob } from "astro/loaders";

const blog = defineCollection({
  loader: glob({ pattern: "**/*.md", base: "./src/blog/posts" }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
    date: z.string(),
    category: z.enum(["Mortgages", "Insurance", "Recalls", "Data Brief", "Methodology"]).default("Data Brief"),
    tags: z.array(z.string()).default([]),
    readingMinutes: z.number().default(4),
  }),
});

export const collections = { blog };
