import { SCENES, type Scene } from "@levi/shared/protocol";

export function ScenePipeline({ scene }: { scene?: Scene }) {
  return <section className="pipeline" aria-label="Scene pipeline">
    <h3 className="micro">Scene pipeline</h3>
    <div className="nodes">
      {SCENES.map(name => <span key={name} aria-current={scene === name ? "step" : undefined}>
        {name.replace("_", " ")}
      </span>)}
    </div>
  </section>;
}
