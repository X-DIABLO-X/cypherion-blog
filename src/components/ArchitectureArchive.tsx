const entries = [
  ["xeon-1", "Xeon-1", "493M decoder with grouped-query attention and RoPE"],
  ["xeon-2", "Xeon-2", "1.216B decoder with query and key RMSNorm"],
  ["xeon-3-v4", "Xeon-3 v4", "Reused middle blocks and periodic NoPE"],
  ["xeon-3-v5", "Xeon-3 v5", "Alternating recurrent and attention blocks"],
  ["xeon-3-v6", "Xeon-3 v6", "Three recurrent blocks per full-attention block"],
  ["xeon-3-v7", "Xeon-3 v7 · ARLoop", "Shared middle blocks with attention over depth"],
  ["xeon-3-v7-both", "Xeon-3 v7 · DAMI + ARLoop", "The combined experimental variant"],
  ["xeon-3-v7-comparison", "Xeon-3 v7 · experiment results", "Two-seed comparison of v6, DAMI, ARLoop and their combination"],
];

export default function ArchitectureArchive() {
  return (
    <section id="architecture-diagram-archive" className="diagram-archive">
      <h2>Architecture diagram archive</h2>
      <p>Select an earlier figure to inspect it at full size.</p>
      <ul>
        {entries.map(([name, title, description]) => {
          const src = "/assets/xeon-3/architecture/" + name + ".svg";
          return (
            <li key={name}>
              <a href={src} data-diagram-title={title + " — " + description}>
                {/* Original vector art with fixed thumbnail framing. */}
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={src} alt="" loading="lazy" decoding="async" />
                <strong>{title}</strong>
                <span>{description}</span>
              </a>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
