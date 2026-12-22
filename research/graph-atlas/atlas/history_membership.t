use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(load_json);

my $pins=load_json('nineteenth.json');
my $groups=index_by('results/next-projects.csv','prefix');
my (%owners,%repos,%seen,%active,%manifests);
my @roots=rows('results/nineteenth-roots.csv');
is(scalar @roots,387,'root occurrences');
for my $r (@roots) {
    my ($w,$p,$repo,$id,$root)=@$r{qw(wave prefix repo pin root)};
    die $p unless $w =~ /^[a-z]+$/ && $root =~ /^[a-f0-9]{40}$/;
    my $m=($manifests{$w}//=load_json("$w.json"));
    die $p unless $m->{$p}[0] eq $repo && $m->{$p}[1] eq $id && !$seen{$w}{$p}{$root}++;
    $repos{$repo}=1;
    push @{$owners{$root}},$p;
    $active{$root}=1 if $w eq 'nineteenth';
}
my @waves=qw(next reserve fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth);
is_deeply([sort keys %seen],[sort @waves],'registered waves');
for my $w (@waves) {
    is_deeply([sort keys %{$seen{$w}}],[sort keys %{$manifests{$w}}],$w);
}
is(scalar keys %repos,226,'distinct repositories');
is(scalar keys %active,47,'current roots');
is_deeply([sort map {join(' ',sort @{$owners{$_}})} grep {@{$owners{$_}}>1} keys %active],
    ['APEXCORE APEXMALHAR'],'shared root');
my $matches=index_by('results/nineteenth-membership.csv','prefix');
is_deeply([sort keys %$pins],[sort keys %$matches],'all projects scanned');
my ($n,@overlap);
for my $p (sort keys %$matches) {
    my $r=$matches->{$p};
    die $p unless $r->{repo} eq $pins->{$p}[0] && $r->{commits}>0;
    $n+=$r->{commits};
    next unless grep {$_} @$r{qw(earlier peer archive full_pairs partial_pairs archive_repos)};
    push @overlap,[$p,@$r{qw(earlier peer archive full_pairs partial_pairs archive_repos)}];
}
is($n,249935,'commit occurrences');
is_deeply(\@overlap,[['LUCENE',0,0,56,28,0,'solr']],'both ends of shared pairs');
isnt($groups->{$_}{scope},'separate',"excluded $_") for qw(APEXMALHAR LUCENE);
done_testing();
