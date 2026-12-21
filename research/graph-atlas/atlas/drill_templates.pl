use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(production);
use Time::HiRes qw(usleep);

my ($root)=@ARGV;
die "expected mirror root" unless $root;
$ENV{GIT_NO_LAZY_FETCH}=1;
$ENV{GIT_NO_REPLACE_OBJECTS}=1;
my $dir="$root/fourteenth/drill.git";
sub git_lines {
    open my $h,'-|','git','-C',$dir,'-c','core.quotePath=false',@_ or die $!;
    local $/="\0";
    my @a=<$h>;
    close $h or die "@_";
    chomp @a;
    return @a;
}
my $manifest=index_by('results/fourteenth-census.csv','issue');
my (%ids,%paths,%seen);
print "issue,java,templates,production_templates,changed_production,changed_templates\n";
for my $r (rows('results/fourteenth-pairs.csv')) {
    next unless $r->{repo} eq 'drill';
    my ($q,$parent,$fix)=@$r{qw(issue parent fix)};
    die $q if $seen{$q}++ || $manifest->{$q}{parent} ne $parent || grep {!/^[a-f0-9]{40}$/} ($parent,$fix);
    my (%java,%templates);
    for my $line (git_lines('ls-tree','-rz',$parent)) {
        next unless $line=~/\.java$/;
        my ($oid,$path)=$line=~/^100(?:644|755) blob ([a-f0-9]{40})\t(.*)$/s or die $line;
        die "$q repeated" if $java{$path}++;
        next unless $path=~m{(?:^|/)codegen/templates/};
        $templates{$path}=1;
        $ids{"$oid\t$path"}++;
        $paths{$path}++;
    }
    die "$q inventory" unless keys(%java)==$manifest->{$q}{regular_java};
    my @expected=$q eq 'DRILL-6530' ? qw(SingleListWriter RepeatedListWriter)
        : $q eq 'DRILL-5039' ? qw(GNewValueFunctions) : ();
    for my $name (@expected) {
        die "$q generated source $name present" if grep {m{(?:^|/)\Q$name\E\.java$}} keys %java;
    }
    my @edited=grep { $java{$_} && production($_,'fourteenth') }
        git_lines('diff-tree','--no-renames','--diff-filter=M','-r','--name-only','-z',$parent,$fix);
    die "$q changed" unless @edited==$r->{files};
    print join(',',$q,scalar keys %java,scalar keys %templates,
        scalar(grep {production($_,'fourteenth')} keys %templates),scalar @edited,
        scalar(grep {$templates{$_}} @edited)),"\n";
    usleep 50000;
}
die 'reports' unless keys(%seen)==130;
warn join(' ',scalar keys %paths,'paths,',scalar keys %ids,'path and blob pairs'),"\n";
