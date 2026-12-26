import TextField from '../components/TextField'

interface Props {
  label?: string
  value: string
  onChange: (value: string) => void
}

function CodeField({ label = 'Код із застосунку', ...props }: Props) {
  return <TextField label={label} required autoFocus autoComplete="one-time-code" maxLength={20} {...props} />
}

export default CodeField
