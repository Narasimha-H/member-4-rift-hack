import React from "react"
import { useJob } from "../context/JobContext"

function StatusBadge({ status }) {
  const cls = status === "COMPLETED" ? "badge success" : status === "FAILED" ? "badge danger" : "badge pending"
  return <span className={cls}>{status}</span>
}

export default function SummaryCard() {
  const { job } = useJob()
  if (!job) return null
  return (
    <div className="card">
      <div className="row">
        <div>
          <h3>Run summary</h3>
          <p><strong>Repository:</strong> {job.repository}</p>
          <p><strong>Branch:</strong> {job.branch || "(not pushed yet)"}</p>
          <p><strong>Iterations:</strong> {job.iterations} / {job.retry_limit}</p>
        </div>
        <div style={{ textAlign: "right" }}>
          <StatusBadge status={job.status} />
          <h2>{job.score}</h2>
        </div>
      </div>
      <div className="row stats">
        <div className="stat">Failures: <strong>{job.total_failures}</strong></div>
        <div className="stat">Fixes: <strong>{job.fixes_applied}</strong></div>
        <div className="stat">CI: <strong>{job.ci_status}</strong></div>
      </div>
    </div>
  )
}
