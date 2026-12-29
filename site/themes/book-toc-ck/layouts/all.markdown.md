{{- with .Params.markdown_text -}}
{{ . }}
{{- else -}}
# {{ .Title }}

{{ with .Description }}{{ . }}{{ end }}

[Original HTML page]({{ with .OutputFormats.Get "HTML" }}{{ .Permalink }}{{ end }})
{{ with .RawContent }}
{{ . }}
{{ end }}
{{ with .Pages }}
## Tools
{{ range . }}
- [{{ .Title }}]({{ with .OutputFormats.Get "Markdown" }}{{ .Permalink }}{{ else }}{{ .Permalink }}{{ end }}){{ with .Description }}: {{ . }}{{ end }}
{{ end }}
{{ end -}}
{{- end -}}
