"""Hide imported answer explanations until the user checks an attempt."""
import re

def prepare(document):
 pattern=rb'<details\b([^>]*)>(\s*<summary\b[^>]*>\s*'+ 'Разбор'.encode()+rb'\s*</summary>)'
 document=re.sub(pattern,rb'<details\1 hidden data-answer-gated>\2',document)
 style=b'<style>details[data-answer-gated][hidden]{display:none!important}</style>'
 return document.replace(b'</head>',style+b'</head>',1)
