function FullAmountCheck({ checked, onChange }: { checked: boolean; onChange: (checked: boolean) => void }) {
  return (
    <label className="flex min-h-9 items-center gap-2 text-sm font-semibold">
      <input type="checkbox" checked={checked} onChange={event => onChange(event.target.checked)} className="size-4.5 shrink-0 accent-brand" />
      Сплатити всю суму
    </label>
  )
}

export default FullAmountCheck
