import Link from "next/link";
import Hero from "@/components/Hero";
import Marquee from "@/components/Marquee";
import Divider from "@/components/Divider";
import FeaturedPost from "@/components/FeaturedPost";
import PostCard from "@/components/PostCard";
import { getAllPosts } from "@/lib/posts";

export default function Home() {
  const posts = getAllPosts();
  const [featured, ...recent] = posts.slice(0, 6);

  return (
    <>
      <Hero count={posts.length} />
      <Marquee />
      <Divider />
      {/* Sits above the divider so the splash passes behind the entries
          rather than spattering across them. */}
      <section id="entries" aria-label="Recent entries" className="relative z-10 mx-auto max-w-[1400px] scroll-mt-20 px-4 pb-20 md:px-7 md:pb-28">
        {featured && <FeaturedPost post={featured} />}
        <div className="flex flex-wrap items-center justify-between gap-4 border-b-2 border-ink pb-5">
          <h2 className="display text-3xl md:text-4xl">RECENT ENTRIES</h2>
          <Link href="/blog/" className="inline-flex items-center gap-3 border-2 border-ink px-4 py-2.5 text-xs font-bold uppercase tracking-wider transition-colors hover:bg-ink hover:text-paper focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blade">
            View all posts <span aria-hidden="true">→</span>
          </Link>
        </div>
        <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {recent.map((post, index) => (
            <PostCard key={post.slug} post={post} index={index + 1} />
          ))}
        </div>
      </section>
    </>
  );
}
