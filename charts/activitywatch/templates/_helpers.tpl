{{- define "activitywatch.name" -}}
{{- default "activitywatch" .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- define "activitywatch.fullname" -}}
{{- printf "%s-%s" .Release.Name (include "activitywatch.name" .) | trunc 48 | trimSuffix "-" -}}
{{- end -}}
{{- define "activitywatch.selector" -}}
app.kubernetes.io/name: {{ include "activitywatch.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}
{{- define "activitywatch.image" -}}
{{- printf "%s:%s" .Values.image.repository (default .Chart.AppVersion .Values.image.tag) -}}
{{- end -}}
