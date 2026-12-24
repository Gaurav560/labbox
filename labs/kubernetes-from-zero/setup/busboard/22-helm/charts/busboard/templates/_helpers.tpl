{{/* Labels every Busboard object carries. */}}
{{- define "busboard.labels" -}}
app.kubernetes.io/part-of: busboard
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/instance: {{ .Release.Name }}
helm.sh/chart: {{ .Chart.Name }}-{{ .Chart.Version }}
{{- end }}
