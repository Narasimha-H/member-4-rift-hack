import React from "react"
import RepoForm from "./components/RepoForm"
import SummaryCard from "./components/SummaryCard"
import FixesTable from "./components/FixesTable"
import Timeline from "./components/Timeline"
import { JobProvider, useJob } from "./context/JobContext"

function Dashboard() {
  const { job } = useJob()

  return (
    <div className="container">
      <h1>Autonomous DevOps Agent</h1>
      <RepoForm />
      {job && (
        <>
          <SummaryCard />
          <FixesTable />
          <Timeline />
        </>
      )}
    </div>
  )
}

export default function App() {
  return (
    <JobProvider>
      <Dashboard />
    </JobProvider>
  )
}
