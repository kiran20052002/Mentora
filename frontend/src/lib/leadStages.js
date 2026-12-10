export const LEAD_STAGES = ['Inquiry', 'Qualified', 'Trial', 'Enrolled', 'Lost']

// Mirrors ALLOWED_STAGE_TRANSITIONS in backend/app/schemas/lead.py so the UI
// only offers moves the API will accept.
export const ALLOWED_STAGE_TRANSITIONS = {
  Inquiry: ['Qualified', 'Trial', 'Lost'],
  Qualified: ['Inquiry', 'Trial', 'Enrolled', 'Lost'],
  Trial: ['Qualified', 'Enrolled', 'Lost'],
  Enrolled: [],
  Lost: ['Inquiry', 'Qualified'],
}

export function canTransition(fromStage, toStage) {
  return (ALLOWED_STAGE_TRANSITIONS[fromStage] || []).includes(toStage)
}

/** The current stage followed by the stages a lead may move to from it. */
export function stageOptionsFor(stage) {
  return [stage, ...(ALLOWED_STAGE_TRANSITIONS[stage] || [])]
}
