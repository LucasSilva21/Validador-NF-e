"""Parsers de XML e PDF."""

from .pdf_parser import parse_pdf
from .xml_parser import parse_xml

__all__ = ["parse_pdf", "parse_xml"]
