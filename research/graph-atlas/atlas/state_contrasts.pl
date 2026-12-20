use strict;
use warnings;
my $root=shift or die "expected a twelfth cache\n";
$ENV{GIT_NO_LAZY_FETCH}=1;
$ENV{GIT_NO_REPLACE_OBJECTS}=1;
my %files=(
    'MRELEASE-697'=>'maven-release-manager/src/main/java/org/apache/maven/shared/release/phase/InputVariablesPhase.java',
    'PHOENIX-1005'=>'phoenix-core/src/main/java/org/apache/phoenix/schema/PMetaDataImpl.java',
);
sub git {
    my $repo=shift;
    open my $h,'-|','git','-C',"$root/$repo.git",@_ or die $!;
    local $/;
    my $data=<$h>;
    close $h or die "@_";
    return $data;
}
my %code;
open my $f,'<','results/twelfth-pairs.csv' or die $!;
while (<$f>) {
    my ($k,$repo,$old,$new)=(split /,/)[0,1,6,7];
    next unless exists $files{$k};
    die $k if exists $code{$k} || git($repo,'rev-parse',"$new^1") ne "$old\n";
    for my $rev ($old,$new) {
        my $src=git($repo,'show',"$rev:$files{$k}");
        $src=~s!//[^\n]*!!g;
        $src=~s/\s+//g;
        push @{$code{$k}},$src;
    }
}
sub ordered {
    my ($src,@phrases)=@_;
    my $i=0;
    for my $s (@phrases) {
        $i=index($src,$s,$i);
        die "missing $s" if $i<0;
        $i+=length($s);
    }
}
my ($release,$index)=('MRELEASE-697','PHOENIX-1005');
my ($original,$updated)=@{$code{$release}};
ordered($original,'releaseDescriptor.getReleaseVersions().get(key)','if(releaseVersion==null)',
    'thrownewReleaseExecutionException','if(scmTagNameFormat!=null)',
    'values.setProperty("version",project.getVersion());','interpolator.addValueSource(',
    'defaultTag=interpolator.interpolate(','defaultTag=project.getArtifactId()+"-"+releaseVersion;');
die "tag delta" unless $original=~s/values\.setProperty\("version",project\.getVersion\(\)\);/values.setProperty("version",releaseVersion);/
    && $original eq $updated;
($original,$updated)=@{$code{$index}};
ordered($original,'addTable(PTabletable)','Cachetables=metaData.clone();',
    'PTableoldTable=tables.put(table.getKey(),table);','newIndexes.addAll(oldIndexes);',
    'if(oldTable!=null){newIndexes.remove(oldTable);}','newIndexes.add(table);',
    'tables.put(parentTable.getKey(),parentTable);','removeTable(PNametenantId,StringtableName)',
    'Cachetables=metaData.clone();','table=tables.remove(newPTableKey(tenantId,tableName))',
    'for(PTableindex:table.getIndexes())','tables.remove(index.getKey())','returnnewPMetaDataImpl(tables);');
my $delta='PNameparent=table.getParentName();PTableparentTable=null;'
    .'if(parent!=null&&(parentTable=tables.get(newPTableKey(tenantId,parent.getString())))!=null){'
    .'List<PTable>oldIndexes=parentTable.getIndexes();if(oldIndexes!=null&&!oldIndexes.isEmpty()){'
    .'List<PTable>newIndexes=Lists.newArrayListWithExpectedSize(oldIndexes.size());'
    .'newIndexes.addAll(oldIndexes);newIndexes.remove(table);'
    .'parentTable=PTableImpl.makePTable(parentTable,table.getTimeStamp(),newIndexes);'
    .'tables.put(parentTable.getKey(),parentTable);}}';
die "index delta" unless $updated=~s/\Q$delta\E// && $original eq $updated;
print "issue,version,input_a,input_b,input_c,observed,invariant_fails\n";
for my $fixed (0,1) {
    my $version=$fixed?'fix':'parent';
    for my $project ('1','1-SNAPSHOT') {
        for my $mapped ('1','absent') {
            for my $format (qw(default version literal)) {
                my $use=$fixed?$mapped:$project;
                my $tag=$mapped eq 'absent'?'reject':$format eq 'default'?"app-$mapped":
                    $format eq 'literal'?'app':"app-$use";
                my $bad=$tag eq 'app-1-SNAPSHOT'?1:0;
                die "version" unless $bad==(!$fixed && $format eq 'version' && $project ne $mapped && $mapped eq '1');
                print join(',',$release,$version,$project,$mapped,$format,$tag,$bad),"\n";
            }
        }
    }
    for my $cached (0,1) {
        for my $sibling (0,1) {
            for my $op (qw(read drop replace drop_add)) {
                my %by_key=(I=>1);
                my @refs=$cached?('I'):();
                push @refs,'J' if $cached && $sibling;
                if ($op=~/^drop/) {
                    delete $by_key{I};
                    @refs=grep {$_ ne 'I'} @refs if $fixed;
                }
                if ($op eq 'replace' || $op eq 'drop_add') {
                    @refs=grep {$_ ne 'I'} @refs if exists $by_key{I};
                    $by_key{I}=1;
                    push @refs,'I' if $cached;
                }
                my $copies=grep {$_ eq 'I'} @refs;
                die "sibling" unless (grep {$_ eq 'J'} @refs)==($sibling && $cached);
                my $bad=$cached && $copies!=scalar(keys %by_key)?1:0;
                die "index" unless $bad==(!$fixed && $cached && $op=~/^drop/);
                print join(',',$index,$version,$cached,$sibling,$op,$copies,$bad),"\n";
            }
        }
    }
}
