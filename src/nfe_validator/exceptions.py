"""Exceções específicas do domínio."""


class NFeError(Exception):
    """Base de todas as exceções do projeto."""


class FileReadError(NFeError):
    """Arquivo inexistente, ilegível ou vazio."""


class ParseError(NFeError):
    """Conteúdo do arquivo malformado (XML quebrado, PDF corrompido...)."""


class UnsupportedDocumentError(NFeError):
    """Arquivo legível, mas não é uma NF-e/NFS-e reconhecida."""
