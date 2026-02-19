import React, { createContext, useContext, useState, useEffect } from "react"

const JobContext = createContext(null)

export function JobProvider({ children }) {
  const [job, setJob] = useState(null)
  const [jobId, setJobId] = useState(null)

  useEffect(() => {
    if (!jobId) return
    let cancelled = false
    const poll = async () => {
      try {
        const res = await fetch(`/status/${jobId}`)
        if (!res.ok) return
        const data = await res.json()
        if (!cancelled) setJob(data)
      } catch (e) {
        console.error(e)
      }
    }
    poll()
    const iv = setInterval(poll, 2000)
    return () => {
      cancelled = true
      clearInterval(iv)
    }
  }, [jobId])

  return (
    <JobContext.Provider value={{ job, setJob, jobId, setJobId }}>{children}</JobContext.Provider>
  )
}

export function useJob() {
  return useContext(JobContext)
}
