import React, { useState } from "react"
import { useJob } from "../context/JobContext"

export default function RepoForm() {
  const { setJobId } = useJob()
  const [repository, setRepository] = useState("")
  const [teamName, setTeamName] = useState("")
  const [leaderName, setLeaderName] = useState("")
  const [retryLimit, setRetryLimit] = useState(5)
  const [loading, setLoading] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setLoading(true)
    try {
      const res = await fetch("/run-agent", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ repository, team_name: teamName, leader_name: leaderName, retry_limit: Number(retryLimit) })
      })
      const data = await res.json()
      if (data.job_id) setJobId(data.job_id)
    } catch (err) {
      console.error(err)
      alert("Failed to start job")
    } finally {
      setLoading(false)
    }
  }

  return (
    <form className="card form" onSubmit={submit}>
      <div className="row">
        <label>Repository URL</label>
        <input value={repository} onChange={e => setRepository(e.target.value)} placeholder="https://github.com/owner/repo" required />
      </div>
      <div className="row">
        <label>Team name</label>
        <input value={teamName} onChange={e => setTeamName(e.target.value)} placeholder="TEAMNAME" required />
      </div>
      <div className="row">
        <label>Leader name</label>
        <input value={leaderName} onChange={e => setLeaderName(e.target.value)} placeholder="LEADERNAME" required />
      </div>
      <div className="row">
        <label>Retry limit</label>
        <input type="number" value={retryLimit} onChange={e => setRetryLimit(e.target.value)} min={1} max={50} />
      </div>
      <div className="row actions">
        <button type="submit" disabled={loading}>{loading ? "Starting…" : "Run Agent"}</button>
      </div>
    </form>
  )
}
