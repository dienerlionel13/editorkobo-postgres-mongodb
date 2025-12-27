"""
Database connection handlers for MongoDB and PostgreSQL
"""

import os
from typing import Optional, Dict, Any, Tuple
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class MongoDBHandler:
    """Handler for MongoDB operations"""
    
    def __init__(self):
        self.host = os.getenv('MONGO_HOST', 'localhost')
        self.port = int(os.getenv('MONGO_PORT', 27017))
        self.database_name = os.getenv('MONGO_DATABASE', 'formhub')
        self.collection_name = os.getenv('MONGO_COLLECTION', 'instances')
        self.username = os.getenv('MONGO_USERNAME', '')
        self.password = os.getenv('MONGO_PASSWORD', '')
        self.client: Optional[MongoClient] = None
        self.db: Optional[Database] = None
        self.collection: Optional[Collection] = None
    
    def connect(self) -> Tuple[bool, str]:
        """Establish connection to MongoDB"""
        try:
            # Build connection URI with authentication if credentials are provided
            if self.username and self.password:
                # URI with authentication
                uri = f"mongodb://{self.username}:{self.password}@{self.host}:{self.port}/"
                self.client = MongoClient(uri, serverSelectionTimeoutMS=5000)
            else:
                # URI without authentication
                self.client = MongoClient(
                    host=self.host,
                    port=self.port,
                    serverSelectionTimeoutMS=5000
                )
            
            # Test connection
            self.client.server_info()
            self.db = self.client[self.database_name]
            self.collection = self.db[self.collection_name]
            return True, f"Connected to MongoDB: {self.host}:{self.port}/{self.database_name}"
        except Exception as e:
            return False, f"MongoDB connection failed: {str(e)}"
    
    def disconnect(self):
        """Close MongoDB connection"""
        if self.client:
            self.client.close()
            self.client = None
    
    def find_by_id(self, instance_id: int) -> Optional[Dict[str, Any]]:
        """Find a document by _id"""
        if self.collection is None:
            return None
        return self.collection.find_one({"_id": instance_id})
    
    def update_document(self, instance_id: int, updates: Dict[str, Any]) -> Tuple[bool, str]:
        """Update a document by _id"""
        try:
            if self.collection is None:
                return False, "Not connected to MongoDB"
            
            result = self.collection.update_one(
                {"_id": instance_id},
                {"$set": updates}
            )
            
            if result.modified_count > 0:
                return True, f"MongoDB: Updated {result.modified_count} document(s)"
            elif result.matched_count > 0:
                return True, "MongoDB: Document matched but no changes made"
            else:
                return False, "MongoDB: No document found with that ID"
        except Exception as e:
            return False, f"MongoDB update error: {str(e)}"
    
    def delete_document(self, instance_id: int) -> Tuple[bool, str]:
        """Delete a document by _id"""
        try:
            if self.collection is None:
                return False, "Not connected to MongoDB"
            
            result = self.collection.delete_one({"_id": instance_id})
            
            if result.deleted_count > 0:
                return True, f"MongoDB: Deleted {result.deleted_count} document(s)"
            else:
                return False, "MongoDB: No document found with that ID"
        except Exception as e:
            return False, f"MongoDB delete error: {str(e)}"


class PostgreSQLHandler:
    """Handler for PostgreSQL operations"""
    
    def __init__(self):
        self.host = os.getenv('PG_HOST', 'localhost')
        self.port = int(os.getenv('PG_PORT', 5432))
        self.database = os.getenv('PG_DATABASE', 'kobocat')
        self.user = os.getenv('PG_USER', 'postgres')
        self.password = os.getenv('PG_PASSWORD', '')
        self.connection = None
    
    def connect(self) -> Tuple[bool, str]:
        """Establish connection to PostgreSQL"""
        try:
            self.connection = psycopg2.connect(
                host=self.host,
                port=self.port,
                database=self.database,
                user=self.user,
                password=self.password,
                connect_timeout=5
            )
            return True, f"Connected to PostgreSQL: {self.host}:{self.port}/{self.database}"
        except Exception as e:
            return False, f"PostgreSQL connection failed: {str(e)}"
    
    def disconnect(self):
        """Close PostgreSQL connection"""
        if self.connection:
            self.connection.close()
            self.connection = None
    
    def find_by_id(self, instance_id: int) -> Optional[Dict[str, Any]]:
        """Find a record by id"""
        if not self.connection:
            return None
        
        try:
            with self.connection.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(
                    "SELECT id, json, xml, date_created, date_modified, status, uuid FROM logger_instance WHERE id = %s",
                    (instance_id,)
                )
                result = cursor.fetchone()
                return dict(result) if result else None
        except Exception as e:
            print(f"PostgreSQL query error: {e}")
            return None
    
    def update_json_and_xml(self, instance_id: int, json_content: str, xml_content: str) -> Tuple[bool, str]:
        """Update JSON and XML columns"""
        try:
            if not self.connection:
                return False, "Not connected to PostgreSQL"
            
            with self.connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE logger_instance 
                    SET json = %s, xml = %s, date_modified = NOW() 
                    WHERE id = %s
                    """,
                    (json_content, xml_content, instance_id)
                )
                self.connection.commit()
                
                if cursor.rowcount > 0:
                    return True, f"PostgreSQL: Updated {cursor.rowcount} record(s)"
                else:
                    return False, "PostgreSQL: No record found with that ID"
        except Exception as e:
            self.connection.rollback()
            return False, f"PostgreSQL update error: {str(e)}"
    
    def soft_delete(self, instance_id: int) -> Tuple[bool, str]:
        """Soft delete by setting values to empty/zero"""
        try:
            if not self.connection:
                return False, "Not connected to PostgreSQL"
            
            with self.connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE logger_instance 
                    SET json = '{}', xml = '', date_modified = NOW(), status = 'deleted'
                    WHERE id = %s
                    """,
                    (instance_id,)
                )
                self.connection.commit()
                
                if cursor.rowcount > 0:
                    return True, f"PostgreSQL: Soft deleted {cursor.rowcount} record(s)"
                else:
                    return False, "PostgreSQL: No record found with that ID"
        except Exception as e:
            self.connection.rollback()
            return False, f"PostgreSQL soft delete error: {str(e)}"
