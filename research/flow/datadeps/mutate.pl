# Compile the project with the mutants of the listed classes, without running them. perl mutate.pl PROJECT WORK_DIR CLASSES_FILE  (needs D4J_HOME)
use strict;
use warnings;
use lib "$ENV{D4J_HOME}/framework/core";
use lib "$ENV{D4J_HOME}/framework/util";
use Constants;
use Project;
use Mutation;

my ($pid, $work, $classes) = @ARGV;
my $project = Project::create_project($pid);
$project->{prog_root} = $work;
my $n = $project->mutate($classes, ["AOR", "LOR", "SOR", "COR", "ROR", "ORU", "LVR", "STD"]);
print "mutants $n\n";
exit($n > 0 ? 0 : 1);
