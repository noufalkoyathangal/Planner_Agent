"""
Business Workflows for retail planning operations.
Implements approval workflows, version control, audit trails, and collaboration features.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Union
from uuid import UUID, uuid4
from enum import Enum
from dataclasses import dataclass, field
import json

from loguru import logger

class WorkflowStatus(str, Enum):
    """Workflow status states"""
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    PUBLISHED = "published"
    ARCHIVED = "archived"

class ActionType(str, Enum):
    """Types of workflow actions"""
    CREATE = "create"
    UPDATE = "update"
    SUBMIT = "submit"
    REVIEW = "review"
    APPROVE = "approve"
    REJECT = "reject"
    PUBLISH = "publish"
    COMMENT = "comment"
    ARCHIVE = "archive"

class UserRole(str, Enum):
    """User roles in the system"""
    PLANNER = "planner"
    SENIOR_PLANNER = "senior_planner"
    BUYER = "buyer"
    MERCHANDISER = "merchandiser"
    REGIONAL_MANAGER = "regional_manager"
    VP_MERCHANDISING = "vp_merchandising"
    ADMIN = "admin"

@dataclass
class WorkflowUser:
    """User information for workflows"""
    user_id: str
    name: str
    email: str
    role: UserRole
    department: str
    permissions: List[str] = field(default_factory=list)

@dataclass
class WorkflowComment:
    """Comment in workflow"""
    comment_id: str
    user_id: str
    user_name: str
    content: str
    timestamp: datetime
    parent_comment_id: Optional[str] = None
    mentions: List[str] = field(default_factory=list)
    attachments: List[str] = field(default_factory=list)

@dataclass
class WorkflowAction:
    """Workflow action/audit entry"""
    action_id: str
    workflow_id: str
    user_id: str
    user_name: str
    action_type: ActionType
    timestamp: datetime
    description: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    previous_status: Optional[WorkflowStatus] = None
    new_status: Optional[WorkflowStatus] = None

@dataclass
class WorkflowVersion:
    """Version of workflow data"""
    version_id: str
    workflow_id: str
    version_number: int
    created_by: str
    created_at: datetime
    data_snapshot: Dict[str, Any]
    changes_summary: str
    tags: List[str] = field(default_factory=list)

@dataclass
class ApprovalRule:
    """Approval rule configuration"""
    rule_id: str
    workflow_type: str
    condition: str  # JSON expression for when rule applies
    required_roles: List[UserRole]
    required_approvers: int
    escalation_hours: Optional[int] = None
    escalation_to: Optional[List[str]] = None

class WorkflowEngine:
    """
    Core workflow engine for managing business processes.
    Handles state transitions, approvals, and business rules.
    """
    
    def __init__(self):
        self.workflows: Dict[str, 'Workflow'] = {}
        self.approval_rules: Dict[str, ApprovalRule] = {}
        self.users: Dict[str, WorkflowUser] = {}
        self.actions_history: List[WorkflowAction] = []
        
        # Initialize default approval rules
        self._initialize_default_approval_rules()
    
    def register_user(self, user: WorkflowUser) -> None:
        """Register a user in the workflow system"""
        self.users[user.user_id] = user
        logger.info(f"Registered user {user.user_id} with role {user.role}")
    
    def add_approval_rule(self, rule: ApprovalRule) -> None:
        """Add an approval rule"""
        self.approval_rules[rule.rule_id] = rule
        logger.info(f"Added approval rule {rule.rule_id}")
    
    async def create_workflow(
        self,
        workflow_type: str,
        creator_id: str,
        data: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """Create a new workflow instance"""
        
        workflow_id = str(uuid4())
        
        workflow = Workflow(
            workflow_id=workflow_id,
            workflow_type=workflow_type,
            creator_id=creator_id,
            created_at=datetime.now(),
            status=WorkflowStatus.DRAFT,
            data=data,
            metadata=metadata or {}
        )
        
        self.workflows[workflow_id] = workflow
        
        # Create initial version
        version = WorkflowVersion(
            version_id=str(uuid4()),
            workflow_id=workflow_id,
            version_number=1,
            created_by=creator_id,
            created_at=datetime.now(),
            data_snapshot=data.copy(),
            changes_summary="Initial version"
        )
        workflow.versions.append(version)
        
        # Log action
        await self._log_action(
            workflow_id=workflow_id,
            user_id=creator_id,
            action_type=ActionType.CREATE,
            description=f"Created {workflow_type} workflow"
        )
        
        logger.info(f"Created workflow {workflow_id} of type {workflow_type}")
        return workflow_id
    
    async def update_workflow(
        self,
        workflow_id: str,
        user_id: str,
        data_updates: Dict[str, Any],
        changes_summary: str
    ) -> bool:
        """Update workflow data"""
        
        workflow = self.workflows.get(workflow_id)
        if not workflow:
            logger.error(f"Workflow {workflow_id} not found")
            return False
        
        # Check permissions
        if not await self._check_update_permission(workflow, user_id):
            logger.error(f"User {user_id} not authorized to update workflow {workflow_id}")
            return False
        
        # Update data
        workflow.data.update(data_updates)
        workflow.last_modified = datetime.now()
        workflow.last_modified_by = user_id
        
        # Create new version
        version = WorkflowVersion(
            version_id=str(uuid4()),
            workflow_id=workflow_id,
            version_number=len(workflow.versions) + 1,
            created_by=user_id,
            created_at=datetime.now(),
            data_snapshot=workflow.data.copy(),
            changes_summary=changes_summary
        )
        workflow.versions.append(version)
        
        # Log action
        await self._log_action(
            workflow_id=workflow_id,
            user_id=user_id,
            action_type=ActionType.UPDATE,
            description=f"Updated workflow: {changes_summary}",
            metadata={"updates": list(data_updates.keys())}
        )
        
        return True
    
    async def submit_for_review(self, workflow_id: str, user_id: str) -> bool:
        """Submit workflow for review"""
        
        workflow = self.workflows.get(workflow_id)
        if not workflow:
            return False
        
        if workflow.status != WorkflowStatus.DRAFT:
            logger.error(f"Workflow {workflow_id} is not in draft status")
            return False
        
        # Validate workflow data
        validation_result = await self._validate_workflow_data(workflow)
        if not validation_result["valid"]:
            logger.error(f"Workflow validation failed: {validation_result['errors']}")
            return False
        
        # Determine required approvers
        required_approvers = await self._determine_required_approvers(workflow)
        workflow.required_approvers = required_approvers
        
        # Change status
        previous_status = workflow.status
        workflow.status = WorkflowStatus.PENDING_REVIEW
        
        # Log action
        await self._log_action(
            workflow_id=workflow_id,
            user_id=user_id,
            action_type=ActionType.SUBMIT,
            description="Submitted workflow for review",
            previous_status=previous_status,
            new_status=workflow.status,
            metadata={"required_approvers": required_approvers}
        )
        
        # Send notifications
        await self._send_notifications(workflow, "submitted_for_review")
        
        return True
    
    async def approve_workflow(
        self, 
        workflow_id: str, 
        approver_id: str, 
        comments: Optional[str] = None
    ) -> bool:
        """Approve a workflow"""
        
        workflow = self.workflows.get(workflow_id)
        if not workflow:
            return False
        
        # Check if user can approve
        if not await self._check_approval_permission(workflow, approver_id):
            logger.error(f"User {approver_id} not authorized to approve workflow {workflow_id}")
            return False
        
        # Add approval
        approval = WorkflowApproval(
            approver_id=approver_id,
            approved_at=datetime.now(),
            comments=comments
        )
        workflow.approvals.append(approval)
        
        # Check if all required approvals are complete
        if len(workflow.approvals) >= len(workflow.required_approvers):
            previous_status = workflow.status
            workflow.status = WorkflowStatus.APPROVED
            workflow.approved_at = datetime.now()
            
            # Log action
            await self._log_action(
                workflow_id=workflow_id,
                user_id=approver_id,
                action_type=ActionType.APPROVE,
                description=f"Approved workflow (final approval)",
                previous_status=previous_status,
                new_status=workflow.status,
                metadata={"comments": comments}
            )
            
            # Send notifications
            await self._send_notifications(workflow, "approved")
        else:
            # Partial approval
            await self._log_action(
                workflow_id=workflow_id,
                user_id=approver_id,
                action_type=ActionType.APPROVE,
                description=f"Approved workflow ({len(workflow.approvals)}/{len(workflow.required_approvers)})",
                metadata={"comments": comments}
            )
        
        return True
    
    async def reject_workflow(
        self, 
        workflow_id: str, 
        rejector_id: str, 
        reason: str
    ) -> bool:
        """Reject a workflow"""
        
        workflow = self.workflows.get(workflow_id)
        if not workflow:
            return False
        
        if not await self._check_approval_permission(workflow, rejector_id):
            return False
        
        previous_status = workflow.status
        workflow.status = WorkflowStatus.REJECTED
        workflow.rejection_reason = reason
        workflow.rejected_at = datetime.now()
        workflow.rejected_by = rejector_id
        
        # Log action
        await self._log_action(
            workflow_id=workflow_id,
            user_id=rejector_id,
            action_type=ActionType.REJECT,
            description=f"Rejected workflow: {reason}",
            previous_status=previous_status,
            new_status=workflow.status,
            metadata={"reason": reason}
        )
        
        # Send notifications
        await self._send_notifications(workflow, "rejected")
        
        return True
    
    async def publish_workflow(self, workflow_id: str, publisher_id: str) -> bool:
        """Publish an approved workflow"""
        
        workflow = self.workflows.get(workflow_id)
        if not workflow:
            return False
        
        if workflow.status != WorkflowStatus.APPROVED:
            logger.error(f"Workflow {workflow_id} is not approved")
            return False
        
        previous_status = workflow.status
        workflow.status = WorkflowStatus.PUBLISHED
        workflow.published_at = datetime.now()
        workflow.published_by = publisher_id
        
        # Log action
        await self._log_action(
            workflow_id=workflow_id,
            user_id=publisher_id,
            action_type=ActionType.PUBLISH,
            description="Published workflow",
            previous_status=previous_status,
            new_status=workflow.status
        )
        
        # Send notifications
        await self._send_notifications(workflow, "published")
        
        return True
    
    async def add_comment(
        self,
        workflow_id: str,
        user_id: str,
        content: str,
        parent_comment_id: Optional[str] = None
    ) -> str:
        """Add a comment to workflow"""
        
        workflow = self.workflows.get(workflow_id)
        if not workflow:
            return ""
        
        user = self.users.get(user_id)
        if not user:
            return ""
        
        comment_id = str(uuid4())
        comment = WorkflowComment(
            comment_id=comment_id,
            user_id=user_id,
            user_name=user.name,
            content=content,
            timestamp=datetime.now(),
            parent_comment_id=parent_comment_id
        )
        
        workflow.comments.append(comment)
        
        # Log action
        await self._log_action(
            workflow_id=workflow_id,
            user_id=user_id,
            action_type=ActionType.COMMENT,
            description="Added comment",
            metadata={"comment_id": comment_id, "content_preview": content[:100]}
        )
        
        return comment_id
    
    def get_workflow(self, workflow_id: str) -> Optional['Workflow']:
        """Get workflow by ID"""
        return self.workflows.get(workflow_id)
    
    def get_workflow_history(self, workflow_id: str) -> List[WorkflowAction]:
        """Get action history for workflow"""
        return [action for action in self.actions_history if action.workflow_id == workflow_id]
    
    def get_user_workflows(
        self, 
        user_id: str, 
        status_filter: Optional[List[WorkflowStatus]] = None
    ) -> List['Workflow']:
        """Get workflows for a specific user"""
        
        user_workflows = []
        for workflow in self.workflows.values():
            if (workflow.creator_id == user_id or 
                user_id in workflow.required_approvers or
                any(approval.approver_id == user_id for approval in workflow.approvals)):
                
                if status_filter is None or workflow.status in status_filter:
                    user_workflows.append(workflow)
        
        return user_workflows
    
    def get_pending_approvals(self, user_id: str) -> List['Workflow']:
        """Get workflows pending approval by user"""
        
        pending = []
        for workflow in self.workflows.values():
            if (workflow.status in [WorkflowStatus.PENDING_REVIEW, WorkflowStatus.UNDER_REVIEW] and
                user_id in workflow.required_approvers and
                not any(approval.approver_id == user_id for approval in workflow.approvals)):
                
                pending.append(workflow)
        
        return pending
    
    async def _check_update_permission(self, workflow: 'Workflow', user_id: str) -> bool:
        """Check if user can update workflow"""
        
        user = self.users.get(user_id)
        if not user:
            return False
        
        # Creator can always update
        if workflow.creator_id == user_id:
            return True
        
        # Certain roles can update
        if user.role in [UserRole.SENIOR_PLANNER, UserRole.MERCHANDISER, UserRole.ADMIN]:
            return True
        
        # Cannot update if published or archived
        if workflow.status in [WorkflowStatus.PUBLISHED, WorkflowStatus.ARCHIVED]:
            return False
        
        return False
    
    async def _check_approval_permission(self, workflow: 'Workflow', user_id: str) -> bool:
        """Check if user can approve workflow"""
        
        user = self.users.get(user_id)
        if not user:
            return False
        
        # Must be in required approvers list
        if user_id not in workflow.required_approvers:
            return False
        
        # Cannot approve own workflow
        if workflow.creator_id == user_id:
            return False
        
        # Must be in correct status
        if workflow.status not in [WorkflowStatus.PENDING_REVIEW, WorkflowStatus.UNDER_REVIEW]:
            return False
        
        # Cannot approve twice
        if any(approval.approver_id == user_id for approval in workflow.approvals):
            return False
        
        return True
    
    async def _determine_required_approvers(self, workflow: 'Workflow') -> List[str]:
        """Determine who needs to approve this workflow"""
        
        required_approvers = []
        
        # Find applicable approval rules
        for rule in self.approval_rules.values():
            if rule.workflow_type == workflow.workflow_type:
                # Simplified rule evaluation - in production would use expression parser
                if self._evaluate_approval_condition(workflow, rule.condition):
                    # Find users with required roles
                    for user_id, user in self.users.items():
                        if user.role in rule.required_roles and user_id != workflow.creator_id:
                            required_approvers.append(user_id)
                            if len(required_approvers) >= rule.required_approvers:
                                break
                    break
        
        return required_approvers
    
    def _evaluate_approval_condition(self, workflow: 'Workflow', condition: str) -> bool:
        """Evaluate approval rule condition"""
        
        # Simplified condition evaluation
        # In production, would use a proper expression parser
        
        if "budget>" in condition:
            budget_threshold = float(condition.split("budget>")[1])
            workflow_budget = workflow.data.get("budget", 0)
            return workflow_budget > budget_threshold
        
        if "category=" in condition:
            required_category = condition.split("category=")[1].strip("\"'")
            workflow_categories = workflow.data.get("categories", [])
            return required_category in workflow_categories
        
        return True  # Default to true
    
    async def _validate_workflow_data(self, workflow: 'Workflow') -> Dict[str, Any]:
        """Validate workflow data before submission"""
        
        errors = []
        
        # Check required fields based on workflow type
        if workflow.workflow_type == "assortment_plan":
            required_fields = ["season", "categories", "budget"]
            for field in required_fields:
                if field not in workflow.data or not workflow.data[field]:
                    errors.append(f"Required field '{field}' is missing or empty")
        
        elif workflow.workflow_type == "buy_plan":
            required_fields = ["purchase_orders", "total_cost"]
            for field in required_fields:
                if field not in workflow.data:
                    errors.append(f"Required field '{field}' is missing")
        
        # Business rule validation
        budget = workflow.data.get("budget", 0)
        if budget <= 0:
            errors.append("Budget must be positive")
        elif budget > 10000000:  # $10M limit
            errors.append("Budget exceeds maximum allowed limit")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors
        }
    
    async def _log_action(
        self,
        workflow_id: str,
        user_id: str,
        action_type: ActionType,
        description: str,
        previous_status: Optional[WorkflowStatus] = None,
        new_status: Optional[WorkflowStatus] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Log a workflow action"""
        
        user = self.users.get(user_id)
        user_name = user.name if user else user_id
        
        action = WorkflowAction(
            action_id=str(uuid4()),
            workflow_id=workflow_id,
            user_id=user_id,
            user_name=user_name,
            action_type=action_type,
            timestamp=datetime.now(),
            description=description,
            previous_status=previous_status,
            new_status=new_status,
            metadata=metadata or {}
        )
        
        self.actions_history.append(action)
    
    async def _send_notifications(self, workflow: 'Workflow', event: str) -> None:
        """Send notifications for workflow events"""
        
        # In production, this would send actual emails/notifications
        logger.info(f"Notification: {event} for workflow {workflow.workflow_id}")
        
        # Example notification logic
        if event == "submitted_for_review":
            for approver_id in workflow.required_approvers:
                approver = self.users.get(approver_id)
                if approver:
                    logger.info(f"Notify {approver.email}: Workflow {workflow.workflow_id} needs approval")
        
        elif event == "approved":
            creator = self.users.get(workflow.creator_id)
            if creator:
                logger.info(f"Notify {creator.email}: Workflow {workflow.workflow_id} approved")
        
        elif event == "rejected":
            creator = self.users.get(workflow.creator_id)
            if creator:
                logger.info(f"Notify {creator.email}: Workflow {workflow.workflow_id} rejected")
    
    def _initialize_default_approval_rules(self) -> None:
        """Initialize default approval rules"""
        
        # High budget assortment plans require VP approval
        high_budget_rule = ApprovalRule(
            rule_id="high_budget_assortment",
            workflow_type="assortment_plan",
            condition="budget>1000000",
            required_roles=[UserRole.VP_MERCHANDISING],
            required_approvers=1,
            escalation_hours=48
        )
        self.add_approval_rule(high_budget_rule)
        
        # Regular assortment plans require senior planner approval
        regular_assortment_rule = ApprovalRule(
            rule_id="regular_assortment",
            workflow_type="assortment_plan",
            condition="budget<=1000000",
            required_roles=[UserRole.SENIOR_PLANNER, UserRole.MERCHANDISER],
            required_approvers=1,
            escalation_hours=24
        )
        self.add_approval_rule(regular_assortment_rule)
        
        # Buy plans require buyer approval
        buy_plan_rule = ApprovalRule(
            rule_id="buy_plan_approval",
            workflow_type="buy_plan",
            condition="total_cost>0",
            required_roles=[UserRole.BUYER, UserRole.MERCHANDISER],
            required_approvers=1,
            escalation_hours=24
        )
        self.add_approval_rule(buy_plan_rule)

@dataclass
class WorkflowApproval:
    """Workflow approval record"""
    approver_id: str
    approved_at: datetime
    comments: Optional[str] = None

@dataclass 
class Workflow:
    """Main workflow data structure"""
    workflow_id: str
    workflow_type: str
    creator_id: str
    created_at: datetime
    status: WorkflowStatus
    data: Dict[str, Any]
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Versioning
    versions: List[WorkflowVersion] = field(default_factory=list)
    
    # Approval workflow
    required_approvers: List[str] = field(default_factory=list)
    approvals: List[WorkflowApproval] = field(default_factory=list)
    
    # Comments and collaboration
    comments: List[WorkflowComment] = field(default_factory=list)
    
    # Status tracking
    last_modified: Optional[datetime] = None
    last_modified_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    published_at: Optional[datetime] = None
    published_by: Optional[str] = None
    rejected_at: Optional[datetime] = None
    rejected_by: Optional[str] = None
    rejection_reason: Optional[str] = None
    
    def get_current_version(self) -> Optional[WorkflowVersion]:
        """Get the current/latest version"""
        return self.versions[-1] if self.versions else None
    
    def get_version(self, version_number: int) -> Optional[WorkflowVersion]:
        """Get specific version by number"""
        for version in self.versions:
            if version.version_number == version_number:
                return version
        return None
    
    def can_be_edited(self) -> bool:
        """Check if workflow can be edited"""
        return self.status in [WorkflowStatus.DRAFT, WorkflowStatus.REJECTED]
    
    def can_be_submitted(self) -> bool:
        """Check if workflow can be submitted for review"""
        return self.status == WorkflowStatus.DRAFT
    
    def can_be_approved(self) -> bool:
        """Check if workflow can be approved"""
        return self.status in [WorkflowStatus.PENDING_REVIEW, WorkflowStatus.UNDER_REVIEW]
    
    def is_fully_approved(self) -> bool:
        """Check if workflow has all required approvals"""
        return len(self.approvals) >= len(self.required_approvers)

# Global workflow engine instance
workflow_engine = WorkflowEngine()

def initialize_demo_users():
    """Initialize demo users for testing"""
    
    users = [
        WorkflowUser("user_001", "Alice Johnson", "alice@company.com", UserRole.PLANNER, "Merchandising"),
        WorkflowUser("user_002", "Bob Smith", "bob@company.com", UserRole.SENIOR_PLANNER, "Merchandising"),
        WorkflowUser("user_003", "Carol Brown", "carol@company.com", UserRole.BUYER, "Purchasing"),
        WorkflowUser("user_004", "David Wilson", "david@company.com", UserRole.MERCHANDISER, "Merchandising"),
        WorkflowUser("user_005", "Eve Davis", "eve@company.com", UserRole.REGIONAL_MANAGER, "Operations"),
        WorkflowUser("user_006", "Frank Miller", "frank@company.com", UserRole.VP_MERCHANDISING, "Executive")
    ]
    
    for user in users:
        workflow_engine.register_user(user)

# Initialize demo users
initialize_demo_users()
