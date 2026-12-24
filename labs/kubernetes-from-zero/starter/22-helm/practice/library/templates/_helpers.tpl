{{/* Two labels for every object of this chart. */}}
{{- define "library.labels" -}}
app: library
release: {{ .Release.Name }}
{{- end }}
