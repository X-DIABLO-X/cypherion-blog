import type { Metadata } from "next";
import BlogExplorer from "@/components/BlogExplorer";
import { getAllPosts, getAllTags } from "@/lib/posts";

export const metadata: Metadata = {
  title: "Blog Archive",
  description: "Browse and search all CYPHERION LOG articles.",
  alternates: { canonical: "/blog/" },
};

export default function BlogArchive() {
  const posts = getAllPosts();

  return (
    <div className="mx-auto max-w-[1400px] px-4 pb-20 pt-24 md:px-7 md:pb-28 md:pt-28">
      <BlogExplorer posts={posts} tags={getAllTags(posts)} />
    </div>
  );
}
