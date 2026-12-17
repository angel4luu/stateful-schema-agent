"""Flujo agéntico mínimo de S3 (004): generar → ejecutar → como máximo una corrección → SQL final.

El flujo es un grafo de LangGraph (R12) que envuelve una configuración de una llamada ya congelada (A0 o C-min); los
nodos usan el cliente y el ejecutor del arnés, de modo que el gasto, los reintentos y el registro no cambian.
"""
