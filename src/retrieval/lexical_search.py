"""Lexical search (BM25-style) for retrieving relevant code chunks."""

import re
from typing import List, Dict, Tuple, Optional
from collections import Counter
from src.logger import setup_logger
from src.models.data_structures import FileChunk, RepositoryIndex

logger = setup_logger(__name__)


class LexicalSearcher:
    """BM25-style lexical search against repository index."""
    
    # BM25 hyperparameters
    K1 = 1.5        # Term frequency saturation
    B = 0.75        # Length normalization
    
    def __init__(self, index: RepositoryIndex):
        """
        Initialize lexical searcher with repository index.
        
        Args:
            index: RepositoryIndex object
        """
        self.index = index
        self.doc_lengths = {}  # file_path -> word count
        self.avg_doc_length = 0
        self.total_docs = len(index.chunks)
        
        # Precompute document statistics
        self._compute_doc_stats()
    
    def _compute_doc_stats(self) -> None:
        """Precompute document length statistics for BM25."""
        total_length = 0
        
        for file_path, chunk in self.index.chunks.items():
            # Count words in content (simple split)
            word_count = len(chunk.content.split())
            self.doc_lengths[file_path] = word_count
            total_length += word_count
        
        self.avg_doc_length = (
            total_length / self.total_docs if self.total_docs > 0 else 0
        )
    
    def _tokenize(self, text: str) -> List[str]:
        """
        Tokenize text into lowercase words.
        
        Args:
            text: Text to tokenize
        
        Returns:
            List of lowercase tokens
        """
        # Remove special characters and split
        tokens = re.findall(r'\b[a-zA-Z_]\w*\b', text.lower())
        return tokens
    
    def _extract_keywords_from_issue(self, issue_text: str) -> Dict[str, float]:
        """
        Extract and weight keywords from issue text.
        
        Args:
            issue_text: Issue title + description
        
        Returns:
            Dict of keyword -> weight
        """
        keywords = {}
        
        # Split issue into lines
        lines = issue_text.split('\n')
        
        for i, line in enumerate(lines):
            weight = 1.0
            
            # Title line gets higher weight
            if i == 0:
                weight = 2.0
            
            # Lines with "error:", "panic:", "bug:" get higher weight
            if any(x in line.lower() for x in ['error:', 'panic:', 'bug:', 'fail:']):
                weight *= 1.5
            
            tokens = self._tokenize(line)
            for token in tokens:
                # Skip very common words
                if len(token) >= 3:  # Minimum 3 chars
                    keywords[token] = keywords.get(token, 0) + weight
        
        return keywords
    
    def _extract_file_references(self, issue_text: str) -> List[str]:
        """
        Extract explicit file references from issue text.
        
        Args:
            issue_text: Issue text
        
        Returns:
            List of referenced file paths
        """
        files = []
        
        # Match patterns like "file.go", "path/to/file.go", "filename"
        patterns = [
            r'(\w+\.go)',           # filename.go
            r'(\w+/\w+\.go)',       # path/filename.go
            r'`([^`]+\.go)`',       # `filename.go` (backticks)
            r'"([^"]+\.go)"',       # "filename.go" (quotes)
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, issue_text, re.IGNORECASE)
            files.extend(matches)
        
        return files
    
    def bm25_score(self, query_tokens: List[str], file_path: str) -> float:
        """
        Calculate BM25 score for a document.
        
        Args:
            query_tokens: Query tokens
            file_path: Document (file path)
        
        Returns:
            BM25 score
        """
        if file_path not in self.index.chunks:
            return 0.0
        
        chunk = self.index.chunks[file_path]
        doc_tokens = self._tokenize(chunk.content)
        doc_length = self.doc_lengths.get(file_path, 0)
        
        # Count term frequencies
        doc_freq = Counter(doc_tokens)
        
        score = 0.0
        
        for token in set(query_tokens):
            # Term frequency in document
            tf = doc_freq.get(token, 0)
            
            if tf == 0:
                continue
            
            # Inverse document frequency (simple: log(total_docs / docs_with_term))
            docs_with_term = len(self.index.keyword_index.get(token, []))
            if docs_with_term == 0:
                continue
            
            idf = __import__('math').log(
                (self.total_docs - docs_with_term + 0.5) / (docs_with_term + 0.5) + 1.0
            )
            
            # BM25 formula
            norm_factor = 1 - self.B + self.B * (doc_length / self.avg_doc_length)
            tf_factor = (tf * (self.K1 + 1)) / (tf + self.K1 * norm_factor)
            
            score += idf * tf_factor
        
        return score
    
    def search(
        self,
        query: str,
        top_k: int = 10,
        min_score: float = 0.0
    ) -> List[Tuple[FileChunk, float]]:
        """
        Search for relevant chunks using lexical (BM25) matching.
        
        Args:
            query: Search query (issue text)
            top_k: Number of results to return
            min_score: Minimum score threshold
        
        Returns:
            List of (FileChunk, score) tuples, sorted by score
        """
        logger.debug(f"Searching for: {query[:100]}...")
        
        # Extract keywords from query
        keywords = self._extract_keywords_from_issue(query)
        query_tokens = list(keywords.keys())
        
        if not query_tokens:
            logger.warning("No keywords extracted from query")
            return []
        
        logger.debug(f"Query tokens: {query_tokens[:10]}...")
        
        # Score all documents
        scores = {}
        
        for file_path in self.index.chunks:
            score = self.bm25_score(query_tokens, file_path)
            if score >= min_score:
                scores[file_path] = score
        
        # Sort by score descending
        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        
        # Get top-k
        results = [
            (self.index.chunks[path], score)
            for path, score in ranked[:top_k]
        ]
        
        logger.debug(f"Found {len(results)} results (top-{top_k})")
        
        return results
    
    def search_exact_file_references(self, query: str) -> List[FileChunk]:
        """
        Search for exact file references in issue text.
        
        Args:
            query: Issue text
        
        Returns:
            List of FileChunk objects for referenced files
        """
        referenced_files = self._extract_file_references(query)
        
        if not referenced_files:
            return []
        
        logger.debug(f"Found file references: {referenced_files}")
        
        results = []
        for ref in referenced_files:
            # Try exact match first
            if ref in self.index.chunks:
                results.append(self.index.chunks[ref])
            else:
                # Try partial match (suffix)
                for file_path in self.index.chunks:
                    if file_path.endswith(ref) or file_path.endswith(f"/{ref}"):
                        results.append(self.index.chunks[file_path])
                        break
        
        return results
    
    def search_with_boost(
        self,
        query: str,
        top_k: int = 10,
        boost_exact_refs: bool = True
    ) -> List[Tuple[FileChunk, float]]:
        """
        Search with boosting for exact file references.
        
        Args:
            query: Issue text
            top_k: Number of results
            boost_exact_refs: Whether to boost exact file references
        
        Returns:
            List of (FileChunk, score) tuples
        """
        # Get lexical search results
        results = self.search(query, top_k=top_k * 2)  # Get more candidates
        
        if not boost_exact_refs:
            return results[:top_k]
        
        # Get exact file references and boost them
        exact_refs = self.search_exact_file_references(query)
        exact_ref_paths = {chunk.file_path for chunk in exact_refs}
        
        # Reorder: exact refs first, then lexical results
        exact_results = []
        lexical_results = []
        
        for chunk, score in results:
            if chunk.file_path in exact_ref_paths:
                # Boost exact references
                exact_results.append((chunk, score * 2.0))
            else:
                lexical_results.append((chunk, score))
        
        # Combine and re-sort
        combined = exact_results + lexical_results
        combined.sort(key=lambda x: x[1], reverse=True)
        
        return combined[:top_k]
