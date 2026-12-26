import TextField from '../components/TextField'

function LoginField({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return (
    <TextField
      label="Логін"
      value={value}
      onChange={onChange}
      required
      minLength={3}
      maxLength={64}
      autoCapitalize="none"
      autoComplete="off"
      spellCheck={false}
      placeholder="ivan.petrenko"
    />
  )
}

export default LoginField
