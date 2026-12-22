use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use Digest::SHA qw(sha256_hex);
my $d=shift or die;
my $parents=index_by('results/twentyfirst-census.csv','issue');
my @git=('git','-C',"$d/nested/maven.git");
print "issue,path,host,repo,parent,tree,entries,regular_java,java_manifest_sha256\n";
for my $m (rows('results/twentyfirst-linked.csv')) {
    die unless $m->{mode} eq '160000' && $m->{target} eq 'maven' && $m->{target_id} eq $m->{object};
    my $sha=$m->{object};
    die unless $sha=~/^[0-9a-f]{40}$/;
    open my $q,'-|',@git,'rev-parse',"$sha^{tree}" or die;
    chomp(my $tree=<$q>);
    close $q or die;
    die unless $tree=~/^[0-9a-f]{40}$/;
    open my $p,'-|',@git,'ls-tree','-rz','--full-tree',$tree or die;
    my %java;
    my $n=0;
    local $/="\0";
    while (<$p>) {
        chomp;
        ++$n;
        die unless /^100(?:644|755) blob ([a-f0-9]{40})\t([^\t\r\n]+)$/;
        my ($oid,$path)=($1,$2);
        next unless $path=~/\.java$/;
        die if exists $java{$path};
        $java{$path}=$oid;
    }
    close $p or die;
    die unless $n==$m->{entries} && keys(%java)==$m->{regular_java};
    my $hash=sha256_hex(join '',map {"$java{$_}  $_\n"} sort keys %java);
    print join(',',@$m{qw(issue path)},$parents->{$m->{issue}}{parent},$m->{target},$sha,$tree,$n,scalar keys %java,$hash),"\n";
}
