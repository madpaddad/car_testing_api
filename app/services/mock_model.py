"""
Car Classification Model Service
CNN model for car brand classification
"""
import torch
from torch import nn
from torchvision import transforms
from PIL import Image
from typing import Dict
import os

# Car classes that the model predicts (from ImageFolder)
CAR_CLASSES = [
    "Audi",
    "Swift",
    "Tota Safari",
    "Toyota Innova"
]


class CNN(nn.Module):
    """CNN Architecture for Car Classification"""
    
    def __init__(self, n=64):
        super().__init__()
        self.n = n

        self.conv1 = nn.Conv2d(3, 16, kernel_size=(5,5), stride=1, padding=1)
        self.bn1 = nn.BatchNorm2d(16)
        self.conv2 = nn.Conv2d(16, 16, kernel_size=(5,5), stride=1, padding=1)
        self.bn2 = nn.BatchNorm2d(16)
        self.conv3 = nn.Conv2d(16, 16, kernel_size=(5,5), stride=1, padding=1)
        self.bn3 = nn.BatchNorm2d(16)

        self.activation = nn.ReLU()
        self.pooling = nn.MaxPool2d(kernel_size=2, stride=2)
        self.dropout = nn.Dropout(p=0.2)

        self.fc1 = nn.Linear((n-16)**2//4, 16)
        self.fc2 = nn.Linear(16, 4)
        self.output = nn.Softmax(dim=1)

    def forward(self, x):
        x = self.activation(self.bn1(self.conv1(x)))
        x = self.pooling(x)
        x = self.dropout(x)

        x = self.activation(self.bn2(self.conv2(x)))
        x = self.pooling(x)
        x = self.dropout(x)

        x = self.activation(self.bn3(self.conv3(x)))
        x = self.pooling(x)
        x = self.dropout(x)

        x = torch.flatten(x, 1)

        x = self.activation(self.fc1(x))
        x = self.dropout(x)
        x = self.fc2(x)

        return self.output(x)


class CarClassifier:
    """Car classification model wrapper"""
    
    def __init__(self, model_path: str):
        self.classes = CAR_CLASSES
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        
        # Image size used during training
        self.n = 64
        
        # Define the same transform used in training
        self.transform = transforms.Compose([
            transforms.Resize((self.n, self.n)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5])
        ])
        
        # Load model
        self.model = CNN(n=self.n).to(self.device)
        self.model.load_state_dict(
            torch.load(model_path, map_location=self.device)
        )
        self.model.eval()
        
        print(f"🤖 CNN model loaded on {self.device}")
    
    def predict(self, image_path: str) -> Dict[str, any]:
        """
        Predict car brand from image
        
        Args:
            image_path: Path to the uploaded image
            
        Returns:
            Dictionary with predicted_class, confidence, and all_predictions
        """
        # Load and preprocess image
        img = Image.open(image_path).convert("RGB")
        img_tensor = self.transform(img)
        img_tensor = img_tensor.unsqueeze(0).to(self.device)  # Add batch dimension
        
        # Make prediction
        with torch.no_grad():
            outputs = self.model(img_tensor)
            probs = outputs[0]  # Model already applies softmax
            conf, pred = torch.max(probs, 0)
        
        predicted_class = self.classes[pred.item()]
        confidence = conf.item()
        
        # Get all class probabilities
        all_predictions = {
            cls: probs[i].item() 
            for i, cls in enumerate(self.classes)
        }
        
        # Sort by confidence
        all_predictions = dict(sorted(
            all_predictions.items(), 
            key=lambda x: x[1], 
            reverse=True
        ))
        
        return {
            "predicted_class": predicted_class,
            "confidence": confidence,
            "all_predictions": all_predictions
        }


# Global model instance
_model = None


def get_model() -> CarClassifier:
    """Get or create model instance"""
    global _model
    if _model is None:
        # Get model path relative to this file
        current_dir = os.path.dirname(os.path.abspath(__file__))
        model_path = os.path.join(current_dir, "../../model/cars_cnn_model.pth")
        model_path = os.path.normpath(model_path)
        
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"Model file not found at: {model_path}")
        
        _model = CarClassifier(model_path)
    return _model
