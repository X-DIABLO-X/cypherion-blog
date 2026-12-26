"use client";

import { useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import PostCard from "./PostCard";
import FeaturedPost from "./FeaturedPost";
import type { PostMeta } from "@/lib/posts";

const TOPIC_PREVIEW_COUNT = 5;

export default function BlogExplorer({
  posts,
  tags,
}: {
  posts: PostMeta[];
  tags: { tag: string; count: number }[];
}) {
  const [query, setQuery] = useState("");
  const [activeTag, setActiveTag] = useState<string | null>(null);
  const [showMoreTopics, setShowMoreTopics] = useState(false);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return posts.filter((p) => {
      const matchesTag = !activeTag || p.tags.includes(activeTag);
      const matchesQuery =
        !q ||
        p.title.toLowerCase().includes(q) ||
        p.description.toLowerCase().includes(q) ||
        p.tags.some((t) => t.toLowerCase().includes(q));
      return matchesTag && matchesQuery;
    });
  }, [posts, query, activeTag]);

  // The lead spread only makes sense on the unfiltered view — once someone is
  // searching, every result should be weighted the same.
  const isBrowsing = !query.trim() && !activeTag;
  const featured = isBrowsing ? filtered[0] : null;
  const topTopics = tags.slice(0, TOPIC_PREVIEW_COUNT);
  const moreTopics = tags.slice(TOPIC_PREVIEW_COUNT);
  const activeExtraTopic = moreTopics.find(({ tag }) => tag === activeTag);
  const visibleTopics = !showMoreTopics && activeExtraTopic ? [...topTopics, activeExtraTopic] : topTopics;

  const topicClass = (selected: boolean) =>
    `tag min-h-8 transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blade ${
      selected ? "border-ink bg-ink text-paper" : "border-ink/25 text-ink/75 hover:border-ink hover:bg-ink/5"
    }`;

  const renderTopic = ({ tag, count }: (typeof tags)[number]) => (
    <button
      key={tag}
      type="button"
      aria-pressed={activeTag === tag}
      onClick={() => setActiveTag((current) => current === tag ? null : tag)}
      className={topicClass(activeTag === tag)}
    >
      {tag} <span className="opacity-70">· {count}</span>
    </button>
  );

  return (
    <>
      {featured && <FeaturedPost post={featured} />}

      <div id="entries" className="scroll-mt-20 border-b-2 border-ink pb-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between sm:gap-6">
          <div className="flex flex-wrap items-baseline gap-x-3 gap-y-2">
            <h2 className="display whitespace-nowrap text-3xl md:text-4xl">
              {isBrowsing ? "ALL ENTRIES" : "RESULTS"}
            </h2>
            <span role="status" className="text-xs text-ink/60">
              {filtered.length} {filtered.length === 1 ? "post" : "posts"}
            </span>
          </div>
          <div className="relative w-full sm:w-72 md:w-80">
            <span aria-hidden="true" className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink/55">
              <svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
                <circle cx="6.5" cy="6.5" r="4" />
                <path d="m9.5 9.5 4 4" />
              </svg>
            </span>
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search articles…"
              aria-label="Search entries"
              className="w-full border border-ink/40 bg-transparent py-2.5 pl-9 pr-3 text-base text-ink placeholder:text-ink/55 focus:border-blade focus:outline focus:outline-1 focus:outline-blade sm:text-sm"
            />
          </div>
        </div>

        <div role="group" aria-label="Filter by topic" className="mt-5">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              aria-pressed={activeTag === null}
              onClick={() => setActiveTag(null)}
              className={topicClass(activeTag === null)}
            >
              All topics
            </button>
            {visibleTopics.map(renderTopic)}
            {moreTopics.length > 0 && (
              <button
                type="button"
                aria-expanded={showMoreTopics}
                aria-controls="entry-more-topics"
                onClick={() => setShowMoreTopics((expanded) => !expanded)}
                className="tag min-h-8 border-dashed border-ink/45 text-ink hover:border-ink hover:bg-ink/5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blade"
              >
                {showMoreTopics ? "Fewer topics" : "More topics"}
              </button>
            )}
          </div>
          <div id="entry-more-topics" hidden={!showMoreTopics}>
            <div className="mt-3 flex flex-wrap gap-2 border-t border-ink/15 pt-3">
              {moreTopics.map(renderTopic)}
            </div>
          </div>
        </div>
      </div>

      {filtered.length === 0 ? (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="panel-static mt-10 flex flex-col items-center gap-2 py-16 text-center"
        >
          <span className="display text-3xl">NO ENTRIES MATCH</span>
          <span className="text-[12px] text-ink/55">
            Try a different tag, or clear the search.
          </span>
        </motion.div>
      ) : (
        <motion.div layout className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          <AnimatePresence mode="popLayout">
            {filtered.map((post, i) => (
              <PostCard key={post.slug} post={post} index={i} />
            ))}
          </AnimatePresence>
        </motion.div>
      )}
    </>
  );
}
