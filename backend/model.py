"""
BERT Classifier Module for ECIB Classification
Uses bert-base-multilingual-cased with classification head
"""

import torch
import torch.nn as nn
from transformers import BertTokenizer, BertModel, BertConfig
from typing import Tuple, Optional
import logging
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Device configuration
DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
MODEL_NAME = 'bert-base-multilingual-cased'


class ECIBClassifier(nn.Module):
    """
    BERT-based classifier for ECIB documents.
    Adds classification head on top of bert-base-multilingual-cased.
    """
    
    def __init__(self, num_classes: int = 2, dropout_prob: float = 0.3):
        super(ECIBClassifier, self).__init__()
        
        self.bert = BertModel.from_pretrained(MODEL_NAME)
        self.dropout = nn.Dropout(dropout_prob)
        
        # Classification head
        hidden_size = self.bert.config.hidden_size  # 768 for bert-base
        self.classifier = nn.Sequential(
            nn.Linear(hidden_size, 256),
            nn.ReLU(),
            nn.Dropout(dropout_prob),
            nn.Linear(256, num_classes)
        )
        
        self.softmax = nn.Softmax(dim=1)
    
    def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Forward pass.
        
        Args:
            input_ids: Token IDs [batch_size, seq_length]
            attention_mask: Attention mask [batch_size, seq_length]
            
        Returns:
            Tuple of (logits, probabilities)
        """
        # Get BERT outputs
        outputs = self.bert(input_ids=input_ids, attention_mask=attention_mask)
        
        # Use [CLS] token representation
        pooled_output = outputs.pooler_output
        pooled_output = self.dropout(pooled_output)
        
        # Classification
        logits = self.classifier(pooled_output)
        probs = self.softmax(logits)
        
        return logits, probs


class BERTModelWrapper:
    """Wrapper class for BERT model loading and inference"""
    
    def __init__(self):
        self.model: Optional[ECIBClassifier] = None
        self.tokenizer: Optional[BertTokenizer] = None
        self.is_loaded = False
        self.max_length = 512
    
    def load_model(self, model_path: Optional[str] = None):
        """
        Load the BERT model and tokenizer.
        
        Args:
            model_path: Optional path to fine-tuned model weights
        """
        try:
            logger.info(f"Loading tokenizer: {MODEL_NAME}")
            self.tokenizer = BertTokenizer.from_pretrained(MODEL_NAME)
            
            logger.info("Initializing ECIB Classifier")
            self.model = ECIBClassifier()
            
            # Load fine-tuned weights if available
            if model_path and os.path.exists(model_path):
                logger.info(f"Loading fine-tuned weights from {model_path}")
                state_dict = torch.load(model_path, map_location=DEVICE)
                self.model.load_state_dict(state_dict)
            else:
                logger.info("Using base model (no fine-tuned weights found)")
            
            self.model.to(DEVICE)
            self.model.eval()
            self.is_loaded = True
            
            logger.info(f"Model loaded successfully on {DEVICE}")
            
        except Exception as e:
            logger.error(f"Error loading model: {e}")
            raise
    
    def predict(self, text: str) -> Tuple[bool, float]:
        """
        Predict TRUE/FALSE for ECIB text.
        
        Args:
            text: Preprocessed ECIB text
            
        Returns:
            Tuple of (is_true: bool, confidence: float)
        """
        if not self.is_loaded:
            self.load_model()
        
        try:
            # Tokenize
            encoding = self.tokenizer(
                text,
                max_length=self.max_length,
                padding='max_length',
                truncation=True,
                return_tensors='pt'
            )
            
            input_ids = encoding['input_ids'].to(DEVICE)
            attention_mask = encoding['attention_mask'].to(DEVICE)
            
            # Inference
            with torch.no_grad():
                logits, probs = self.model(input_ids, attention_mask)
            
            # Get prediction
            # Class 0 = FALSE, Class 1 = TRUE
            pred_class = torch.argmax(probs, dim=1).item()
            confidence = probs[0][pred_class].item()
            
            is_true = pred_class == 1
            
            return is_true, confidence
            
        except Exception as e:
            logger.error(f"Error during prediction: {e}")
            # Default to FALSE on error
            return False, 0.0
    
    def predict_batch(self, texts: list) -> list:
        """
        Batch prediction for multiple texts.
        
        Args:
            texts: List of preprocessed ECIB texts
            
        Returns:
            List of (is_true, confidence) tuples
        """
        if not self.is_loaded:
            self.load_model()
        
        results = []
        batch_size = 16
        
        for i in range(0, len(texts), batch_size):
            batch_texts = texts[i:i + batch_size]
            
            try:
                # Tokenize batch
                encoding = self.tokenizer(
                    batch_texts,
                    max_length=self.max_length,
                    padding='max_length',
                    truncation=True,
                    return_tensors='pt'
                )
                
                input_ids = encoding['input_ids'].to(DEVICE)
                attention_mask = encoding['attention_mask'].to(DEVICE)
                
                # Inference
                with torch.no_grad():
                    logits, probs = self.model(input_ids, attention_mask)
                
                # Get predictions
                pred_classes = torch.argmax(probs, dim=1)
                
                for j, pred_class in enumerate(pred_classes):
                    confidence = probs[j][pred_class].item()
                    is_true = pred_class.item() == 1
                    results.append((is_true, confidence))
                    
            except Exception as e:
                logger.error(f"Error during batch prediction: {e}")
                # Default to FALSE for this batch
                for _ in batch_texts:
                    results.append((False, 0.0))
        
        return results


# Singleton instance
_model_wrapper: Optional[BERTModelWrapper] = None


def get_model() -> BERTModelWrapper:
    """Get or create model wrapper singleton"""
    global _model_wrapper
    if _model_wrapper is None:
        _model_wrapper = BERTModelWrapper()
    return _model_wrapper


def load_model(model_path: Optional[str] = None):
    """Load the BERT model"""
    wrapper = get_model()
    wrapper.load_model(model_path)
    return wrapper


def predict(text: str) -> Tuple[bool, float]:
    """Convenience function for single prediction"""
    return get_model().predict(text)


def predict_batch(texts: list) -> list:
    """Convenience function for batch prediction"""
    return get_model().predict_batch(texts)
